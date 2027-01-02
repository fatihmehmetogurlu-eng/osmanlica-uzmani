#!/usr/bin/env python3
"""
Osmanlıca Uzmanı — Sıfır Bağımlılıklı Stdio MCP Sunucusu (JSON-RPC 2.0)

Gemini CLI, Claude Desktop ve diğer MCP istemcileri için 17 yerel Osmanlıca aracı sunar.
Yalnızca Python 3 standart kütüphanesi kullanır.
"""
import base64
import dataclasses
import hashlib
import io
import json
import os
import sqlite3
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent


def _resolve_db_path() -> Optional[Path]:
    env_profile = os.environ.get("OSMANLICA_PROFILE", "").strip()
    if env_profile == "public_local" or os.environ.get("OSMANLICA_PUBLIC_ONLY", "").strip() in ("1", "true", "yes"):
        from osmanlica_core import resolve_kb_path
        p = resolve_kb_path(profile="public_local", base_dir=SCRIPT_DIR)
        return p if p.is_file() else None
    env_p = os.environ.get("OSMANLICA_DB_PATH", "").strip()
    env_home = os.environ.get("OSMANLICA_HOME", "").strip()
    candidates: List[Path] = []
    if env_p:
        candidates.append(Path(env_p).expanduser())
    if env_home:
        h = Path(env_home).expanduser()
        candidates.extend([h / "osmanlica_kb.db", h / "osmanlica_public_kb.db"])
    candidates.extend([
        SCRIPT_DIR / "osmanlica_kb.db",
        SCRIPT_DIR / "osmanlica_public_kb.db",
        SCRIPT_DIR.parent.parent.parent / "data" / "osmanlica_kb.db",
        Path.home() / ".osmanlica-uzmani" / "osmanlica_public_kb.db",
    ])
    for c in candidates:
        if c.is_file():
            return c.resolve()
    return None


def _resolve_scripts_dir() -> Optional[Path]:
    candidates = [
        SCRIPT_DIR if (SCRIPT_DIR / "rasm_ara.py").is_file() else None,
        SCRIPT_DIR / "osmanlica-uzmani" / "scripts",
        SCRIPT_DIR / "skills" / "osmanlica-uzmani" / "scripts",
    ]
    for c in candidates:
        if c is not None and c.is_dir() and (c / "rasm_ara.py").is_file():
            return c.resolve()
    return None


DB_PATH = _resolve_db_path()
SCRIPTS_DIR = _resolve_scripts_dir()

if DB_PATH is not None:
    os.environ.setdefault("OSMANLICA_DB_PATH", str(DB_PATH))
if SCRIPTS_DIR is not None and str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def _to_jsonable(obj: Any) -> Any:
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, dict):
        return {str(k): _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_to_jsonable(v) for v in obj]
    return obj


def _connect_db() -> sqlite3.Connection:
    from osmanlica_core import open_kb_readonly
    env_profile = os.environ.get("OSMANLICA_PROFILE", "").strip()
    if env_profile == "public_local" or os.environ.get("OSMANLICA_PUBLIC_ONLY", "").strip() in ("1", "true", "yes"):
        conn = open_kb_readonly(profile="public_local", base_dir=SCRIPT_DIR)
    else:
        if DB_PATH is None:
            raise FileNotFoundError("osmanlica_kb.db bulunamadı.")
        conn = sqlite3.connect(f"{Path(DB_PATH).resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
    ).fetchone()
    return row is not None


# --- Araç Uygulamaları (12 Araç) ---

def tool_rasm_ara(args: Dict[str, Any]) -> Any:
    import rasm_ara

    query = str(args.get("query", "")).strip()
    if not query:
        return {"error": "query parametresi gerekli."}
    from osmanlica_core import lugatim_url
    _res = rasm_ara.search_rasm(
        query,
        search_places=bool(args.get("search_places", False)),
        search_latin=bool(args.get("search_latin", False)),
        strip_suffix=bool(args.get("strip_suffix", True)),
        paleo_flexible=bool(args.get("paleo_flexible", False)),
        limit=int(args.get("limit", 20)),
        prev_word=args.get("prev_word") or None,
        next_word=args.get("next_word") or None,
        script_type=str(args.get("hat_turu") or args.get("script_type") or "genel"),
        century=int(args["yuzyil"]) if args.get("yuzyil") else None,
        prev_latin=args.get("prev_latin") or None,
        prev2_latin=args.get("prev2_latin") or None,
        next_latin=args.get("next_latin") or None,
        next2_latin=args.get("next2_latin") or None,
        belge_turu=args.get("belge_turu") or None,
        fon_kodu=args.get("fon_kodu") or None,
        belge_varliklari=args.get("belge_varliklari") or None,
    )
    if isinstance(_res, dict):
        _res.setdefault("cevrimici_lugat_url", lugatim_url(query))
    return _res


_ALLOWED_IMAGE_EXTS = {".webp", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".pdf"}
_FORBIDDEN_PATH_PREFIXES = ("/etc", "/private/etc", "/System", "/usr", "/bin", "/sbin")
# Oturum içi eksiksiz sayfalama takibi (dosya yolu + SHA-256 + sayfa + işleme parametreleri)
_SESSION_SEEN_LINES: Dict[tuple, set] = {}
_SESSION_SEEN_CROPS: Dict[tuple, set] = {}


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def _is_filesystem_root(p: Path) -> bool:
    return str(p) in ("/", "\\") or p == p.parent or len(p.parts) <= 1


def _get_allowed_image_roots() -> List[Path]:
    """
    İzinli görüntü okuma/yazma çalışma alanlarını döndürür.
    OSMANLICA_ALLOWED_IMAGE_ROOTS tanımlı değilse SINIRSIZ erişime ASLA izin vermez;
    yalnızca varsayılan güvenli kullanıcı ve çalışma dizinleriyle sınırlar.
    """
    allowed_env = os.environ.get("OSMANLICA_ALLOWED_IMAGE_ROOTS", "").strip()
    if allowed_env:
        roots = [Path(r).expanduser().resolve() for r in allowed_env.split(os.pathsep) if r.strip()]
        return [r for r in roots if not _is_filesystem_root(r)]
    candidates = [
        (SCRIPT_DIR / "work").resolve(),
        Path.cwd().resolve(),
        (Path.home() / "Desktop").resolve(),
        (Path.home() / "Documents").resolve(),
        (Path.home() / "Downloads").resolve(),
        Path(tempfile.gettempdir()).resolve(),
    ]
    safe_roots: List[Path] = []
    for r in candidates:
        rs = str(r)
        if _is_filesystem_root(r) or r == Path.home().resolve():
            continue
        if any(rs == p or rs.startswith(p + "/") for p in _FORBIDDEN_PATH_PREFIXES):
            continue
        if r not in safe_roots:
            safe_roots.append(r)
    return safe_roots


def _validate_safe_image_path(raw_path: str) -> Path:
    """Güvenli çalışma alanı kısıtlaması + Türkçe NFC/NFD dosya adı çözümü."""
    if not raw_path or not str(raw_path).strip():
        raise ValueError("dosya_yolu parametresi gerekli.")
    s = str(raw_path).strip()
    if ".." in Path(s).parts:
        raise PermissionError("Güvenlik ihlali: '..' içeren dosya yollarına izin verilmez.")
    cand = Path(s).expanduser()
    if not cand.exists():
        for form in ("NFC", "NFD"):
            alt = Path(unicodedata.normalize(form, s)).expanduser()
            if alt.exists():
                cand = alt
                break
    resolved = cand.resolve()
    res_str = str(resolved)
    for pref in _FORBIDDEN_PATH_PREFIXES:
        if res_str == pref or res_str.startswith(pref + "/"):
            raise PermissionError(f"Güvenlik ihlali: sistem dizinine erişim yasaktır ({pref}).")
    for sensitive in (".ssh", ".aws", ".gnupg", ".gemini"):
        if sensitive in resolved.parts:
            raise PermissionError(f"Güvenlik ihlali: hassas dizine erişim yasaktır ({sensitive}).")
    allowed_roots = _get_allowed_image_roots()
    if not allowed_roots or not any(resolved == r or r in resolved.parents for r in allowed_roots):
        raise PermissionError(
            "Güvenlik ihlali: dosya izinli çalışma alanları dışında. "
            "Belgeyi Desktop/Documents/Downloads/work klasörüne taşıyın veya OSMANLICA_ALLOWED_IMAGE_ROOTS tanımlayın."
        )
    if not resolved.is_file():
        raise FileNotFoundError(
            f"Belge dosyası bulunamadı veya erişilemiyor: {raw_path}. "
            "Dosya aktarımı başarısızsa kesin okuma yapmayın; geçerli yerel dosya yolunu isteyin."
        )
    if resolved.suffix.lower() not in _ALLOWED_IMAGE_EXTS:
        raise ValueError(f"Desteklenmeyen dosya uzantısı: {resolved.suffix}. İzinli: {sorted(_ALLOWED_IMAGE_EXTS)}")
    return resolved


def _encode_image_for_mcp(
    img_path: Path,
    max_edge: int = 1800,
    quality: int = 92,
    lossless: Optional[bool] = None,
) -> Dict[str, Any]:
    """Görüntüyü yapay zekânın doğrudan görebileceği MCP image content bloğuna dönüştürür."""
    from PIL import Image

    if lossless is None:
        lossless = os.environ.get("OSMANLICA_MCP_LOSSLESS", "").strip().lower() in ("1", "true", "yes")
    with Image.open(img_path) as im:
        im = im.convert("RGB")
        if max(im.width, im.height) > max_edge:
            im.thumbnail((max_edge, max_edge), Image.LANCZOS)
        buf = io.BytesIO()
        if lossless:
            im.save(buf, format="PNG", optimize=True)
            mime_type = "image/png"
        else:
            im.save(buf, format="JPEG", quality=quality)
            mime_type = "image/jpeg"
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return {
            "type": "image",
            "data": b64,
            "mimeType": mime_type,
            "_meta": {"dosya": img_path.name, "boyut": [im.width, im.height], "kayipsiz": bool(lossless)},
        }


def _validate_safe_output_dir(out_arg: str, prefix: str) -> Path:
    """İzinli çalışma alanı dışında yazmayı ve mevcut kullanıcı dosyalarının üzerine yazmayı engeller."""
    import time as _time

    if not out_arg or not out_arg.strip():
        return Path(tempfile.mkdtemp(prefix=prefix))
    s = out_arg.strip()
    if ".." in Path(s).parts:
        raise PermissionError("Güvenlik ihlali: outdir içinde '..' yasaktır.")
    resolved = Path(s).expanduser().resolve()
    res_str = str(resolved)
    for pref in _FORBIDDEN_PATH_PREFIXES:
        if res_str == pref or res_str.startswith(pref + "/"):
            raise PermissionError(f"Güvenlik ihlali: sistem dizinine yazılamaz ({pref}).")
    for sensitive in (".ssh", ".aws", ".gnupg", ".gemini"):
        if sensitive in resolved.parts:
            raise PermissionError(f"Güvenlik ihlali: hassas dizine yazılamaz ({sensitive}).")
    allowed_roots = _get_allowed_image_roots()
    if not allowed_roots or not any(resolved == r or r in resolved.parents for r in allowed_roots):
        raise PermissionError(
            "Güvenlik ihlali: outdir izinli çalışma alanları dışında. "
            "OSMANLICA_ALLOWED_IMAGE_ROOTS veya varsayılan güvenli dizinler (work/Desktop/Documents/Downloads/tmp) kullanılmalıdır."
        )
    # Mevcut kullanıcı dosyalarının üzerine yazmayı engelle: klasör doluysa yeni alt klasör aç
    if resolved.exists() and resolved.is_dir() and any(resolved.iterdir()):
        resolved = resolved / f"run_{int(_time.time() * 1000)}"
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _load_hat_atlasi_card(hat_turu: Optional[str]) -> Optional[Dict[str, Any]]:
    if not hat_turu:
        return None
    norm = str(hat_turu).strip().lower().replace("'", "").replace("’", "").replace("â", "a").replace("î", "i").replace("û", "u")
    if "divan" in norm:
        key = "divani"
    elif "siyak" in norm:
        key = "siyakat"
    elif "talik" in norm or "taliq" in norm:
        key = "talik"
    elif "nesih" in norm or "sulus" in norm:
        key = "nesih"
    elif "matbu" in norm:
        key = "matbu"
    elif "rik" in norm:
        key = "rika"
    else:
        return None
    for base in (
        SCRIPT_DIR / "osmanlica-uzmani" / "references",
        SCRIPT_DIR / "skills" / "osmanlica-uzmani" / "references",
        SCRIPT_DIR.parent / "references",
    ):
        atlas_path = base / "hat_atlasi.json"
        if atlas_path.is_file():
            try:
                card = (json.loads(atlas_path.read_text(encoding="utf-8")).get("scripts") or {}).get(key)
                if card:
                    return {"hat_kodu": key, **card}
            except Exception:
                pass
    return None


def tool_belge_hazirla(args: Dict[str, Any]) -> Any:
    import belge_hazirla

    src_path = _validate_safe_image_path(str(args.get("dosya_yolu", "")))
    sayfa = int(args.get("sayfa", 0))
    rotate = float(args["dondur"]) if args.get("dondur") is not None else None
    arka_kusma_temizle = bool(args.get("arka_kusma_temizle", False))
    oto_yon = bool(args.get("oto_yon", False))
    hat_turu = str(args.get("hat_turu", "") or "").strip() or None
    kayipsiz_arg = args.get("kayipsiz")
    kayipsiz: Optional[bool] = bool(kayipsiz_arg) if kayipsiz_arg is not None else None
    max_inline = max(0, min(6, int(args.get("max_inline_images", 4))))
    kesit_ids = args.get("kesit_ids")

    outdir = _validate_safe_output_dir(str(args.get("outdir", "")), prefix="osmanlica_belge_")

    manifest = belge_hazirla.prepare_document_bundle(
        str(src_path), str(outdir), page_num=sayfa, rotate=rotate, clean_bleed_through=arka_kusma_temizle, auto_orient=oto_yon
    )
    all_ids = [k["id"] for k in manifest.get("kesitler", [])]
    if isinstance(kesit_ids, list) and kesit_ids:
        selected_ids = [str(cid) for cid in kesit_ids if str(cid) in all_ids]
    else:
        priority_ids = [
            "01_tam_belge",
            "01b_numarali_satir_kilavuzu",
            "01c_sauvola_temiz_kagit",
            "02_ust_antet_serlevha",
            "06b_muhur_imza_kesiti",
            "03_ana_metin_ve_derkenar",
            "04_serit_1_ust",
        ]
        selected_ids = [cid for cid in priority_ids if cid in all_ids]

    by_id = {k["id"]: k for k in manifest.get("kesitler", [])}
    mcp_images = []
    shown_ids = []
    for cid in selected_ids:
        if len(mcp_images) >= max_inline:
            break
        if cid in by_id:
            mcp_images.append(_encode_image_for_mcp(Path(by_id[cid]["tam_yol"]), lossless=kayipsiz))
            shown_ids.append(cid)

    src_sha = _file_sha256(src_path)
    crop_key = (str(src_path), src_sha, sayfa, rotate)
    seen_crops = _SESSION_SEEN_CROPS.setdefault(crop_key, set())
    seen_crops.update(shown_ids)
    unshown_ids = [cid for cid in all_ids if cid not in seen_crops]
    all_crops_sent = len(unshown_ids) == 0
    return {
        "durum": "HAZIR",
        "sayfa": sayfa,
        "dosya_sha256": src_sha,
        "orijinal_korundu": True,
        "orijinal_boyut": manifest["orijinal_boyut"],
        "egim_acisi": manifest["egim_acisi"],
        "arka_kusma_temizlendi": manifest.get("arka_kusma_temizlendi", False),
        "bolgeler": manifest.get("bolgeler", []),
        **({"hat_atlasi_hatirlatma": _load_hat_atlasi_card(hat_turu)} if _load_hat_atlasi_card(hat_turu) else {}),
        "kesit_sayisi": manifest["kesit_sayisi"],
        "inline_gorsel_sayisi": len(mcp_images),
        "gosterilen_kesit_ids": shown_ids,
        "oturumda_gonderilen_kesit_ids": [cid for cid in all_ids if cid in seen_crops],
        "oturumda_gorulen_kesit_ids": [cid for cid in all_ids if cid in seen_crops],
        "gosterilmeyen_kesit_ids": unshown_ids,
        "tum_kesitler_gonderildi": all_crops_sent,
        "tum_kesitler_goruldu": all_crops_sent,
        "sonraki_cagri_onerisi": (
            {"arac": "belge_hazirla", "kesit_ids": unshown_ids[:max(1, max_inline)]}
            if unshown_ids
            else None
        ),
        "kesitler": [
            {"id": k["id"], "dosya": k["dosya"], "baslik": k["baslik"], "boyut": k["boyut"], "dogrulandi": k["dogrulandi"]}
            for k in manifest["kesitler"]
        ],
        "manifest_dosyasi": Path(manifest["manifest_yolu"]).name,
        "cikti_klasoru": str(outdir),
        "uyari": (
            "Görüntü bloklarının gönderilmiş olması modelin bunları incelediğini tek başına garanti etmez; "
            "her kesiti bizzat inceleyin ve tüm kesitler gönderilmeden eksiksiz okuma iddia etmeyin."
        ),
        "_mcp_images": mcp_images,
    }


def tool_satir_bol(args: Dict[str, Any]) -> Any:
    import belge_hazirla

    src_path = _validate_safe_image_path(str(args.get("dosya_yolu", "")))
    sayfa = int(args.get("sayfa", 0))
    kes = bool(args.get("kes", True))
    egri_duzlestir = bool(args.get("egri_duzlestir", True))
    backend = str(args.get("backend", "auto") or "auto")
    sutun_algila = bool(args.get("sutun_algila", True))
    cift_gorunum = bool(args.get("cift_gorunum", False))
    poligon_maske = bool(args.get("poligon_maske", True))
    hat_turu = str(args.get("hat_turu", "") or "").strip() or None
    kayipsiz_arg = args.get("kayipsiz")
    kayipsiz: Optional[bool] = bool(kayipsiz_arg) if kayipsiz_arg is not None else None
    max_inline = max(0, min(6, int(args.get("max_inline_images", 4))))
    satir_bas = max(1, int(args.get("satir_baslangic", 1)))
    satir_bit = int(args["satir_bitis"]) if args.get("satir_bitis") is not None else None

    outdir = _validate_safe_output_dir(str(args.get("outdir", "")), prefix="osmanlica_satir_")

    res = belge_hazirla.segment_document_lines(
        str(src_path),
        str(outdir),
        page_num=sayfa,
        cut_lines=kes,
        straighten_curved=egri_duzlestir,
        backend=backend,
        detect_columns=sutun_algila,
        dual_view=cift_gorunum,
        polygon_mask=poligon_maske,
        lossless_crops=True if kayipsiz is None else bool(kayipsiz),
    )
    all_lines = res.get("satirlar", [])
    total_lines = len(all_lines)
    eff_end = min(total_lines, satir_bit) if satir_bit is not None else total_lines

    mcp_images = []
    shown_line_nos = []
    if max_inline >= 1 and satir_bas == 1 and res.get("kilavuz_gorsel"):
        mcp_images.append(_encode_image_for_mcp(Path(res["kilavuz_gorsel"]), max_edge=1800, quality=92, lossless=kayipsiz))

    for s in all_lines:
        sno = int(s.get("satir_no", 0))
        if sno < satir_bas or sno > eff_end:
            continue
        if len(mcp_images) >= max_inline:
            break
        if s.get("tam_yol"):
            mcp_images.append(_encode_image_for_mcp(Path(s["tam_yol"]), max_edge=2000, quality=92, lossless=kayipsiz))
            shown_line_nos.append(sno)
        if cift_gorunum and s.get("sauvola_tam_yol") and len(mcp_images) < max_inline:
            mcp_images.append(_encode_image_for_mcp(Path(s["sauvola_tam_yol"]), max_edge=2000, quality=92, lossless=kayipsiz))

    src_sha = _file_sha256(src_path)
    line_key = (str(src_path), src_sha, sayfa, kes, egri_duzlestir, backend, sutun_algila, cift_gorunum)
    seen_lines = _SESSION_SEEN_LINES.setdefault(line_key, set())
    seen_lines.update(shown_line_nos)
    expected_set = set(range(1, total_lines + 1))
    missing_lines = sorted(expected_set - seen_lines)
    all_seen = total_lines > 0 and len(missing_lines) == 0
    hat_card = _load_hat_atlasi_card(hat_turu)
    return {
        "durum": "HAZIR",
        "sayfa": sayfa,
        "dosya_sha256": src_sha,
        "orijinal_boyut": res["orijinal_boyut"],
        "genel_egim_derece": res["genel_egim_derece"],
        "backend": res.get("backend", backend),
        "sutun_sayisi": res.get("sutun_sayisi", 1),
        "cift_gorunum": bool(cift_gorunum),
        "kesit_formati": res.get("kesit_formati", "png"),
        "sayfa_damga_bolgeleri": res.get("sayfa_damga_bolgeleri", []),
        "qc_ozeti": res.get("qc_ozeti"),
        **({"hat_atlasi_hatirlatma": hat_card} if hat_card else {}),
        "satir_sayisi": total_lines,
        "inline_gorsel_sayisi": len(mcp_images),
        "gosterilen_satirlar": shown_line_nos,
        "oturumda_gonderilen_satirlar": sorted(seen_lines),
        "oturumda_gorulen_satirlar": sorted(seen_lines),
        "eksik_satirlar": missing_lines,
        "tum_satirlar_gonderildi": all_seen,
        "tum_satirlar_goruldu": all_seen,
        "kalan_satir_araligi": [missing_lines[0], missing_lines[-1]] if missing_lines else None,
        "sonraki_cagri_onerisi": (
            {
                "arac": "satir_bol",
                "satir_baslangic": missing_lines[0],
                "satir_bitis": min(total_lines, missing_lines[0] + max(1, max_inline) - 1),
            }
            if missing_lines
            else None
        ),
        "satirlar": [
            {
                "satir_no": s.get("satir_no"),
                "sutun_no": s.get("sutun_no", 1),
                "dosya": s.get("dosya"),
                **({"sauvola_dosya": s.get("sauvola_dosya")} if s.get("sauvola_dosya") else {}),
                "y_top": s.get("y_top"),
                "y_bot": s.get("y_bot"),
                "boyut": s.get("boyut"),
                "bolge_turu": s.get("bolge_turu"),
                "qc_durum": s.get("qc_durum"),
                "qc_uyarilari": s.get("qc_uyarilari", []),
                "murekkep_orani": s.get("murekkep_orani"),
                "ham_dosya": s.get("ham_dosya"),
                "orijinal_sayfa_bbox_px": s.get("orijinal_sayfa_bbox_px"),
                "uygulanan_donusumler": s.get("uygulanan_donusumler", []),
                "damga_kutusu": s.get("damga_kutusu"),
                "dogrulandi": s.get("dogrulandi", True),
            }
            for s in all_lines
        ],
        "cikti_klasoru": str(outdir),
        "uyari": (
            "Görüntü bloklarının gönderilmiş olması modelin bunları incelediğini tek başına garanti etmez; "
            "her satır görüntüsünü bizzat inceleyin ve tum_satirlar_goruldu=false iken tam okuma iddia etmeyin."
        ),
        "_mcp_images": mcp_images,
    }


def tool_satir_rasm_coz(args: Dict[str, Any]) -> Any:
    import rasm_ara
    satir = args.get("satir_arapca", "")
    if not satir:
        return {"error": "satir_arapca parametresi gerekli."}
    return rasm_ara.solve_line_rasm(
        satir,
        hat_turu=str(args.get("hat_turu") or "genel"),
        belge_turu=args.get("belge_turu") or None,
        fon_kodu=args.get("fon_kodu") or None,
        yuzyil=int(args["yuzyil"]) if args.get("yuzyil") else None,
        beam_width=int(args.get("beam_width", 12)),
        per_token_k=int(args.get("per_token_k", 15)),
        belge_varliklari=args.get("belge_varliklari") or None,
    )


def tool_duzeltme_kaydet(args: Dict[str, Any]) -> Any:
    import feedback_memory
    dogru_latin = str(args.get("dogru_latin", "")).strip()
    if not dogru_latin:
        return {"error": "dogru_latin parametresi gerekli."}
    raw_gorsel = str(args.get("gorsel_yolu", "") or "").strip()
    safe_gorsel = str(_validate_safe_image_path(raw_gorsel)) if raw_gorsel else ""
    bbox = args.get("bbox_yuzde")
    bbox_list = [float(v) for v in bbox] if (isinstance(bbox, list) and len(bbox) == 4) else None
    return feedback_memory.record_correction(
        dogru_latin=dogru_latin,
        yanlis_okuma=str(args.get("yanlis_okuma", "") or ""),
        dogru_arapca=str(args.get("dogru_arapca", "") or ""),
        rasm_iskelet=str(args.get("rasm_iskelet", "") or ""),
        hat_turu=str(args.get("hat_turu", "genel") or "genel"),
        prev_latin=str(args.get("prev_latin", "") or ""),
        next_latin=str(args.get("next_latin", "") or ""),
        notlar=str(args.get("notlar", "") or ""),
        gorsel_yolu=safe_gorsel,
        bbox_yuzde=bbox_list,
        belge_id=str(args.get("belge_id", "") or ""),
        belge_turu=str(args.get("belge_turu", "") or ""),
        fon_kodu=str(args.get("fon_kodu", "") or ""),
        tarih_donem=str(args.get("tarih_donem", "") or ""),
        uzman_onayi=bool(args.get("uzman_onayi", False)),
        uzman_kimligi=str(args.get("uzman_kimligi", "") or ""),
        kaynak_lisans=str(args.get("kaynak_lisans", "private_local") or "private_local"),
        transkripsiyon_standardi=str(args.get("transkripsiyon_standardi", "akademik_genel") or "akademik_genel"),
        veri_kullanim_izni=str(args.get("veri_kullanim_izni", "local_only") or "local_only"),
        izin_onayi=bool(args.get("izin_onayi", False)),
        izin_yetkilisi=str(args.get("izin_yetkilisi", "") or ""),
    )


def tool_gorsel_kelime_ara(args: Dict[str, Any]) -> Any:
    import feedback_memory
    raw_gorsel = str(args.get("gorsel_yolu", "") or "").strip()
    safe_gorsel = str(_validate_safe_image_path(raw_gorsel)) if raw_gorsel else ""
    limit = max(1, min(20, int(args.get("limit", 6))))
    max_inline = max(0, min(6, int(args.get("max_inline_images", 4))))
    kayipsiz = bool(args.get("kayipsiz", True))
    res = feedback_memory.search_visual_examples(
        sorgu_latin=str(args.get("sorgu_latin", "") or ""),
        sorgu_arapca=str(args.get("sorgu_arapca", "") or ""),
        rasm_iskelet=str(args.get("rasm_iskelet", "") or ""),
        hat_turu=str(args.get("hat_turu", "") or ""),
        fon_kodu=str(args.get("fon_kodu", "") or ""),
        gorsel_yolu=safe_gorsel,
        sadece_onayli=bool(args.get("sadece_onayli", True)),
        limit=limit,
    )
    mcp_images: List[Dict[str, Any]] = []
    for item in res.get("sonuclar", []):
        if len(mcp_images) >= max_inline:
            break
        cp = str(item.get("kelime_gorsel_yolu") or "").strip()
        if cp and Path(cp).is_file():
            mcp_images.append(_encode_image_for_mcp(Path(cp), max_edge=1200, lossless=kayipsiz))
    res["inline_gorsel_sayisi"] = len(mcp_images)
    if mcp_images:
        res["_mcp_images"] = mcp_images
    return res


def tool_satir_htr_oku(args: Dict[str, Any]) -> Any:
    import post_ocr_dogrula
    src_path = _validate_safe_image_path(str(args.get("dosya_yolu", "")))
    hat_turu = str(args.get("hat_turu") or "genel")
    threshold = float(args.get("guven_esigi", 0.65))
    backend_req = str(args.get("backend") or "auto").strip().lower()
    cihaz = str(args.get("cihaz") or "auto").strip().lower()
    rasm_coz = bool(args.get("rasm_coz", True))

    kraken_model = os.environ.get("OSMANLICA_KRAKEN_MODEL", "").strip()
    vlm_model = os.environ.get("OSMANLICA_HTR_MODEL_PATH", "").strip()
    disable_auto_azra = os.environ.get("OSMANLICA_HTR_DISABLE_AUTO_AZRA", "").strip().lower() in ("1", "true", "yes")

    import htr_engine
    htr_py = htr_engine.resolve_htr_python(script_dir=SCRIPT_DIR)
    use_kraken = False
    use_azra = False
    use_qwen_lora = False
    default_lora_dir = SCRIPT_DIR / "models" / "osmanlica_qwen25vl_lora_final"
    use_churro = backend_req == "churro"
    if backend_req == "kraken":
        use_kraken = True
    elif backend_req == "qwen_lora":
        use_qwen_lora = True
    elif backend_req == "azra":
        use_azra = True
    elif backend_req == "auto":
        if kraken_model and Path(kraken_model).is_file() and not vlm_model and htr_py is None:
            use_kraken = True
        elif (vlm_model or htr_py is not None) and not disable_auto_azra:
            use_azra = True
        elif kraken_model and Path(kraken_model).is_file():
            use_kraken = True

    if not use_churro and not use_kraken and not use_azra and not use_qwen_lora:
        return {
            "durum": "yerel_model_yapilandirilmadi",
            "dosya": src_path.name,
            "hat_turu": hat_turu,
            "mesaj": (
                "Yerel uzman HTR modeli yapılandırılmamış. OttomanNLP/Azra-1-Mini-0.8b için "
                ".venv_htr (OSMANLICA_HTR_PYTHON) veya OSMANLICA_HTR_MODEL_PATH; Kraken için "
                "OSMANLICA_KRAKEN_MODEL ayarlayın. Şimdilik satir_bol + satir_rasm_coz kullanın."
            ),
            "yedek_oneri": ["satir_bol", "satir_rasm_coz", "bolge_yakinlastir"],
        }

    def _attach_rasm(raw_text: str, out_payload: Dict[str, Any]) -> Dict[str, Any]:
        if rasm_coz and raw_text and any("\u0600" <= ch <= "\u06ff" for ch in raw_text):
            try:
                import rasm_ara
                out_payload["rasm_cozum"] = rasm_ara.solve_line_rasm(raw_text, hat_turu=hat_turu, beam_width=8, per_token_k=10)
            except Exception as exc:
                out_payload["rasm_cozum_hatasi"] = f"{type(exc).__name__}: {exc}"
        return out_payload

    if use_kraken:
        kraken_path = Path(kraken_model).expanduser() if kraken_model else None
        if not kraken_model or kraken_path is None or not kraken_path.is_file():
            return {
                "durum": "yerel_model_bulunamadi",
                "backend": "kraken",
                "OSMANLICA_KRAKEN_MODEL": kraken_model,
                "mesaj": (
                    "Kraken HTR için geçerli bir .mlmodel dosyası yapılandırılmamış veya bulunamadı "
                    "(OSMANLICA_KRAKEN_MODEL). Kraken satır bölütleme (blla) HTR tanıma değildir."
                ),
            }
        res = htr_engine.run_htr_subprocess(
            [src_path],
            backend="kraken",
            device=cihaz,
            model_path=str(kraken_path),
            script_dir=SCRIPT_DIR,
            timeout=180,
        )
        if res.get("durum") != "ok" or not res.get("results"):
            return res
        first = res["results"][0]
        raw_text = str(first.get("ham_metin") or "").strip()
        token_entries = list(first.get("token_entries") or [])
        out = {
            "durum": "ok",
            "backend": "kraken",
            "model": res.get("model") or kraken_path.name,
            "load_seconds": res.get("load_seconds"),
            "seconds": first.get("seconds"),
            "ham_metin": raw_text,
            "gorsel_kanit_ayrimi": {
                "ham_htr_metni": raw_text,
                "gorsel_kesit_yolu": str(src_path),
                "insan_dogrulamasi_degildir": True,
                "kalibre_edildi": False,
                "metinsel_destek_notu": "HTR çıktısı insan onaylı görsel kanıt değildir; sözlük ve rasm adayları yalnızca metinsel destektir.",
            },
            "guven_kapisi": post_ocr_dogrula.gate_ocr_prior(
                token_entries, threshold=threshold, hat_turu=hat_turu, gorsel_kesit_yolu=str(src_path)
            ),
        }
        return _attach_rasm(raw_text, out)

    if use_churro:
        target_backend = "churro"
        target_model = os.environ.get("OSMANLICA_CHURRO_MODEL", "").strip()
    elif use_qwen_lora:
        target_backend = "qwen_lora"
        target_model = vlm_model or str(default_lora_dir)
    else:
        target_backend = "azra"
        target_model = vlm_model or ""
    if htr_py is None:
        return {
            "durum": "yerel_model_bulunamadi",
            "backend": target_backend,
            "OSMANLICA_HTR_MODEL_PATH": target_model,
            "mesaj": ".venv_htr (bin/python veya Scripts/python.exe) veya OSMANLICA_HTR_PYTHON bulunamadı.",
        }
    res = htr_engine.run_htr_subprocess(
        [src_path],
        backend=target_backend,
        device=cihaz,
        model_path=target_model or None,
        script_dir=SCRIPT_DIR,
        timeout=600 if use_qwen_lora else 180,
    )
    if res.get("durum") != "ok":
        return res
    if not res.get("results") or (use_churro and res.get("backend") != "churro"):
        return {"durum": "backend_hatasi", "backend": target_backend, "error": "HTR yanıtı doğrulanamadı"}
    first = res["results"][0]
    raw_text = str(first.get("ham_metin") or "").strip()
    token_entries = list(first.get("token_entries") or [])
    out = {
        "durum": "ok",
        "backend": target_backend,
        "model": res.get("model"),
        **({"base_model": res.get("base_model")} if res.get("base_model") else {}),
        "device": res.get("device"),
        "dtype": res.get("dtype"),
        "load_seconds": res.get("load_seconds"),
        "seconds": first.get("seconds"),
        "ham_metin": raw_text,
        **({"ham_arapca": first.get("ham_arapca")} if first.get("ham_arapca") else {}),
        **({"ham_latin": first.get("ham_latin")} if first.get("ham_latin") else {}),
        **({"ham_cikti": first.get("ham_cikti")} if first.get("ham_cikti") else {}),
        **{
            k: first[k]
            for k in ("loop_detected", "loop_recovered", "loop_unresolved", "hit_token_limit", "aspect_squashed", "scaled_image_size")
            if k in first
        },
        "gorsel_kanit_ayrimi": {
            "ham_htr_metni": raw_text,
            "gorsel_kesit_yolu": str(src_path),
            "insan_dogrulamasi_degildir": True,
            "kalibre_edildi": False,
            "metinsel_destek_notu": "HTR çıktısı insan onaylı görsel kanıt değildir; sözlük ve rasm adayları yalnızca metinsel destektir.",
        },
        "guven_kapisi": post_ocr_dogrula.gate_ocr_prior(
            token_entries, threshold=threshold, hat_turu=hat_turu, gorsel_kesit_yolu=str(src_path)
        ),
    }
    return _attach_rasm(raw_text, out)


def tool_takvim_cevir(args: Dict[str, Any]) -> Any:
    import takvim_cevir

    hicri = str(args.get("hicri", "")).strip()
    rumi = str(args.get("rumi", "")).strip()
    miladi = str(args.get("miladi", "")).strip()
    metin = str(args.get("metin", "")).strip()

    if metin and not hicri and not rumi and not miladi:
        return {"tespit_edilen_tarihler": takvim_cevir.extract_dates_from_text(metin)}

    result: Dict[str, Any] = {}
    h_iso = None
    r_iso = None

    if miladi:
        y, m, d = takvim_cevir.parse_date_string(miladi, calendar_type="miladi")
        result["miladi_donusum"] = takvim_cevir.convert_all(y, m, d, source_type="miladi")

    if hicri:
        parsed_h = takvim_cevir.parse_date_string(hicri, calendar_type="hicri")
        if parsed_h:
            y, m, d = parsed_h
            conv_h = takvim_cevir.convert_all(y, m, d, source_type="hicri")
            result["hicri_donusum"] = conv_h
            h_iso = conv_h.get("miladi", {}).get("iso")
        else:
            result["hicri_hata"] = f"Tarih ayrıştırılamadı: {hicri}"

    if rumi:
        parsed_r = takvim_cevir.parse_date_string(rumi, calendar_type="rumi")
        if parsed_r:
            y, m, d = parsed_r
            conv_r = takvim_cevir.convert_all(y, m, d, source_type="rumi")
            result["rumi_donusum"] = conv_r
            r_iso = conv_r.get("miladi", {}).get("iso")
        else:
            result["rumi_hata"] = f"Tarih ayrıştırılamadı: {rumi}"

    if h_iso and r_iso:
        if h_iso == r_iso:
            result["capraz_tutarlilik"] = (
                "TUTARLI (Hicrî ve Rûmî aynı Milâdî güne denk geliyor)"
            )
        else:
            result["capraz_tutarlilik"] = (
                f"UYUŞMAZLIK (Hicrî={h_iso}, Rûmî={r_iso})"
            )

    if not result:
        return {"error": "hicri, rumi, miladi veya metin parametrelerinden en az biri gerekli."}
    return result


def tool_yer_adi_ara(args: Dict[str, Any]) -> Any:
    import yer_adi_ara

    term = str(args.get("term", "")).strip()
    if not term:
        return {"error": "term parametresi gerekli."}
    birim_filter = args.get("birim_filter") or None
    limit = int(args.get("limit", 15))
    return yer_adi_ara.search_place_names(term, birim_filter=birim_filter, limit=limit)


def tool_ibare_ara(args: Dict[str, Any]) -> Any:
    import ibare_ara

    query = str(args.get("query", "")).strip()
    if not query:
        return {"error": "query parametresi gerekli."}
    kategori = str(args.get("kategori", "")).strip()
    limit = int(args.get("limit", 20))
    return ibare_ara.search_ibare(query, kategori=kategori, limit=limit)


def tool_siyakat_coz(args: Dict[str, Any]) -> Any:
    import siyakat

    kalemler = args.get("kalemler")
    beyan_yekun = args.get("beyan_edilen_yekun")
    if isinstance(kalemler, list) and beyan_yekun is not None:
        return siyakat.yekun_dogrula(kalemler, beyan_yekun, birim=str(args.get("birim", "akçe")))

    dizi = str(args.get("dizi", "")).strip()
    sayi = args.get("sayi")
    if sayi is not None and str(sayi).strip() != "":
        n = int(sayi)
        return siyakat.yaz(n)
    if not dizi:
        return {"error": "dizi, sayi veya (kalemler ve beyan_edilen_yekun) parametresi gerekli."}
    return siyakat.siyakat_coz(dizi)


def _validate_safe_data_path(raw_path: str, allowed_exts: set) -> Path:
    if not raw_path or not str(raw_path).strip():
        raise ValueError("dosya yolu boş olamaz.")
    p = Path(str(raw_path).strip()).expanduser().resolve()
    p_str = str(p)
    for pref in _FORBIDDEN_PATH_PREFIXES:
        if p_str == pref or p_str.startswith(pref + "/"):
            raise PermissionError(f"Güvenlik nedeniyle bu sistem yoluna erişilemez: {p_str}")
    allowed_roots = _get_allowed_image_roots()
    if not any(p == r or str(p).startswith(str(r) + os.sep) for r in allowed_roots):
        raise PermissionError(
            "Dosya izinli çalışma alanı dışında. Güvenlik için dosyayı çalışma dizinine kopyalayın "
            "veya OSMANLICA_ALLOWED_IMAGE_ROOTS ile açıkça yetkilendirin."
        )
    if p.suffix.lower() not in allowed_exts:
        raise ValueError(f"Desteklenmeyen dosya uzantısı: {p.suffix}")
    if not p.is_file():
        raise FileNotFoundError(f"Dosya bulunamadı: {p}")
    return p


def tool_pagexml_iiif_islem(args: Dict[str, Any]) -> Any:
    import pagexml_iiif

    islem = str(args.get("islem", "") or "").strip().lower()
    if islem == "parse_iiif":
        if args.get("manifest_json") is not None:
            kaynak = args.get("manifest_json")
        else:
            raw_src = str(args.get("kaynak", "") or "").strip()
            if raw_src.startswith(("http://", "https://")) or raw_src.startswith("{"):
                kaynak = raw_src
            else:
                kaynak = _validate_safe_data_path(raw_src, {".json"})
        allow_net = bool(args.get("allow_network", False))
        return pagexml_iiif.parse_iiif_manifest(kaynak, allow_network=allow_net)
    if islem == "import_pagexml":
        xml_yolu = str(args.get("xml_yolu", "") or "").strip()
        if not xml_yolu:
            return {"error": "xml_yolu parametresi gerekli."}
        safe_xml = _validate_safe_data_path(xml_yolu, {".xml"})
        return pagexml_iiif.import_pagexml(safe_xml)
    if islem in ("export_pagexml", "export_altoxml"):
        out_dir = _validate_safe_output_dir(str(args.get("outdir", "")), prefix="osmanlica_xml_")
        img_size = args.get("gorsel_boyut") or [1000, 1400]
        lines = args.get("satirlar") or []
        img_name = str(args.get("gorsel_adi", "belge.png"))
        trans = args.get("transkripsiyonlar") or {}
        if islem == "export_pagexml":
            dest = pagexml_iiif.export_pagexml(tuple(img_size), lines, img_name, out_dir / "page.xml", transcriptions=trans)
        else:
            dest = pagexml_iiif.export_altoxml(tuple(img_size), lines, img_name, out_dir / "alto.xml", transcriptions=trans)
        return {"durum": "ok", "islem": islem, "dosya_yolu": str(dest), "satir_sayisi": len(lines)}
    return {"error": f"Geçersiz islem: {islem} (export_pagexml | import_pagexml | export_altoxml | parse_iiif)"}


def tool_ebced_hesapla(args: Dict[str, Any]) -> Any:
    import ebced_hesapla

    metin = str(args.get("metin", "")).strip()
    if not metin:
        return {"error": "metin parametresi gerekli."}
    te_merbuta_val = int(args.get("te_merbuta_val", 400))
    seddeli = bool(args.get("seddeli", False))
    hedef_yil = args.get("hedef_yil")
    hedef_yil_int = int(hedef_yil) if hedef_yil not in (None, "") else None
    return ebced_hesapla.hesapla_ebced(
        metin,
        te_merbuta_val=te_merbuta_val,
        seddeli=seddeli,
        hedef_yil=hedef_yil_int,
    )


def tool_olcu_sikke_fon_ara(args: Dict[str, Any]) -> Any:
    import olcu_sikke_fon

    metin = str(args.get("metin", "")).strip()
    if not metin:
        return {"error": "metin parametresi gerekli."}
    return olcu_sikke_fon.analyze_fon_elkab_units(metin)


def tool_bilgi_bankasi_ara(args: Dict[str, Any]) -> Any:
    sorgu = str(args.get("sorgu", "")).strip()
    tablo = str(args.get("tablo", "tumu")).strip().lower()
    limit = max(1, min(int(args.get("limit", 15)), 50))
    if not sorgu:
        return {"error": "sorgu parametresi gerekli."}

    like_q = f"%{sorgu}%"
    conn = _connect_db()
    from osmanlica_core import get_version, lugatim_url
    out: Dict[str, Any] = {
        "sorgu": sorgu,
        "db_name": DB_PATH.name if DB_PATH else "osmanlica_public_kb.db",
        "version": get_version(SCRIPT_DIR),
        "cevrimici_lugat_url": lugatim_url(sorgu),
    }
    try:
        if tablo in ("tumu", "sozluk") and _table_exists(conn, "sozluk"):
            rows = conn.execute(
                "SELECT kelime, osmanlica_yazilis, anlam, kaynak FROM sozluk "
                "WHERE kelime LIKE ? OR norm_kelime LIKE ? OR osmanlica_yazilis LIKE ? "
                "OR anlam LIKE ? LIMIT ?",
                (like_q, like_q, like_q, like_q, limit),
            ).fetchall()
            out["sozluk"] = [dict(r) for r in rows]

        if tablo in ("tumu", "diplomatik") and _table_exists(conn, "diplomatik_kaliplar"):
            rows = conn.execute(
                "SELECT kategori, belge_turu, osmanlica_yazilis, transkripsiyon, aciklama "
                "FROM diplomatik_kaliplar "
                "WHERE osmanlica_yazilis LIKE ? OR transkripsiyon LIKE ? OR aciklama LIKE ? "
                "LIMIT ?",
                (like_q, like_q, like_q, limit),
            ).fetchall()
            out["diplomatik_kaliplar"] = [dict(r) for r in rows]

        if tablo in ("tumu", "siyakat") and _table_exists(conn, "siyakat_ve_rumuzat"):
            rows = conn.execute(
                "SELECT kategori, osmanlica_rumuz, okunus_ve_anlam, aciklama "
                "FROM siyakat_ve_rumuzat "
                "WHERE osmanlica_rumuz LIKE ? OR okunus_ve_anlam LIKE ? OR aciklama LIKE ? "
                "LIMIT ?",
                (like_q, like_q, like_q, limit),
            ).fetchall()
            out["siyakat_ve_rumuzat"] = [dict(r) for r in rows]

        if tablo in ("tumu", "kitap") and _table_exists(conn, "kitap_sayfalari"):
            rows = conn.execute(
                "SELECT kitap_adi, sayfa_no, substr(icerik, 1, 500) AS ozet "
                "FROM kitap_sayfalari WHERE icerik LIKE ? LIMIT ?",
                (like_q, min(limit, 10)),
            ).fetchall()
            out["kitap_sayfalari"] = [dict(r) for r in rows]

        if tablo in ("tumu", "rical") and _table_exists(conn, "rical_kronoloji"):
            r_cols = {r[1] for r in conn.execute("PRAGMA table_info(rical_kronoloji)").fetchall()}
            has_ext = {"devlet_bolge", "kategori", "osmanlica_ad", "alternatif_adlar"}.issubset(r_cols)
            sel = (
                "ad_unvan, imza_kisa, makam, hicri_bas, hicri_bit, miladi_aralik, "
                "devlet_bolge, kategori, osmanlica_ad, alternatif_adlar, notlar"
                if has_ext
                else "ad_unvan, imza_kisa, makam, hicri_bas, hicri_bit, miladi_aralik, notlar"
            )
            if sorgu.isdigit() and 3 <= len(sorgu) <= 4:
                yr = int(sorgu)
                h_yr = int(round((yr - 622) * 33.0 / 32.0)) if 1350 <= yr <= 1925 else yr
                rows = conn.execute(
                    f"SELECT {sel} FROM rical_kronoloji WHERE hicri_bas <= ? AND hicri_bit >= ? LIMIT ?",
                    (h_yr, h_yr, limit),
                ).fetchall()
            elif has_ext:
                tr_fold = str.maketrans("âîûêôçğışöüÂÎÛÊÔÇĞIŞÖÜ", "aiueocgisouaiueocgisou")
                nq = f"%{sorgu.replace('İ', 'i').replace('I', 'i').lower().translate(tr_fold)}%"
                rows = conn.execute(
                    f"SELECT {sel} FROM rical_kronoloji WHERE "
                    "ad_unvan LIKE ? OR imza_kisa LIKE ? OR imza_norm LIKE ? OR makam LIKE ? "
                    "OR devlet_bolge LIKE ? OR osmanlica_ad LIKE ? OR alternatif_adlar LIKE ? OR notlar LIKE ? "
                    "LIMIT ?",
                    (like_q, like_q, nq, like_q, like_q, like_q, like_q, like_q, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT {sel} FROM rical_kronoloji WHERE "
                    "ad_unvan LIKE ? OR imza_kisa LIKE ? OR imza_norm LIKE ? OR makam LIKE ? OR notlar LIKE ? "
                    "LIMIT ?",
                    (like_q, like_q, like_q, like_q, like_q, limit),
                ).fetchall()
            out["rical_kronoloji"] = [dict(r) for r in rows]
    finally:
        conn.close()

    return out


def tool_metin_dogrula(args: Dict[str, Any]) -> Any:
    import post_ocr_dogrula

    metin = str(args.get("metin", "") or "").strip()
    okuma_a = str(args.get("okuma_a", "") or "").strip()
    okuma_b = str(args.get("okuma_b", "") or "").strip()
    okumalar = args.get("okumalar") if isinstance(args.get("okumalar"), list) else []
    hicri_yil = int(args["hicri_yil"]) if args.get("hicri_yil") else 0
    sinirsel_ner = bool(args.get("sinirsel_ner", False))
    sinirsel_sirala = bool(args.get("sinirsel_sirala", False))
    belge_turu = str(args.get("belge_turu", "") or "").strip()

    if not metin and not (okuma_a and okuma_b) and len(okumalar) < 2:
        return {"error": "metin, (okuma_a ve okuma_b) veya okumalar (en az 2 öğe) parametreleri gerekli."}

    out: Dict[str, Any] = {}
    if len(okumalar) >= 2:
        out["coklu_konsensus"] = post_ocr_dogrula.align_multi_readings(okumalar)
    if okuma_a and okuma_b:
        out["konsensus"] = post_ocr_dogrula.align_dual_readings(okuma_a, okuma_b)
    if metin:
        out["dogrulama"] = post_ocr_dogrula.verify_transcription(metin, hicri_yil=hicri_yil, belge_turu=belge_turu)
        if sinirsel_ner:
            import neural_lm
            out["sinirsel_ner"] = neural_lm.run_neural_subprocess(
                task="ner", text=metin, belge_turu=belge_turu, script_dir=SCRIPT_DIR
            )
        if sinirsel_sirala:
            import neural_lm
            reranks = []
            oov_items = (out["dogrulama"].get("oov_kelimeler") or [])[:5]
            for item in oov_items:
                cands = [str(c.get("kelime", c) if isinstance(c, dict) else c) for c in (item.get("akilli_oneriler") or [])[:8]]
                if not cands:
                    continue
                rr = neural_lm.run_neural_subprocess(
                    task="mlm_rerank",
                    prev_text=str(item.get("onceki_kelime", "") or ""),
                    next_text=str(item.get("sonraki_kelime", "") or ""),
                    candidates=cands,
                    belge_turu=belge_turu,
                    script_dir=SCRIPT_DIR,
                )
                reranks.append({"kelime": item.get("kelime"), **rr})
            out["baglamsal_sinyal"] = {
                "not": "Danışman bağlamsal sinyaldir (multi_token_pll); görsel/rasm öneri sırasını değiştirmez.",
                "ogeler": reranks,
            }
    return out


def tool_bolge_yakinlastir(args: Dict[str, Any]) -> Any:
    import re as _re
    import belge_hazirla

    src_path = _validate_safe_image_path(str(args.get("dosya_yolu", "")))
    sayfa = int(args.get("sayfa", 0))
    x1_yuzde = float(args.get("x1_yuzde", 0.0))
    y1_yuzde = float(args.get("y1_yuzde", 0.0))
    x2_yuzde = float(args.get("x2_yuzde", 100.0))
    y2_yuzde = float(args.get("y2_yuzde", 100.0))
    olcek = float(args.get("olcek", 3.0))
    kayipsiz_arg = args.get("kayipsiz")
    kayipsiz: Optional[bool] = bool(kayipsiz_arg) if kayipsiz_arg is not None else None
    outdir = _validate_safe_output_dir(str(args.get("outdir", "")), prefix="osmanlica_zoom_")

    zoom_res = belge_hazirla.zoom_region_triptych(
        str(src_path),
        str(outdir),
        x1_pct=x1_yuzde,
        y1_pct=y1_yuzde,
        x2_pct=x2_yuzde,
        y2_pct=y2_yuzde,
        page_num=sayfa,
        scale=olcek,
    )
    img_blk = _encode_image_for_mcp(Path(zoom_res["tam_yol"]), max_edge=2200, quality=94, lossless=kayipsiz)

    out: Dict[str, Any] = {
        "durum": "HAZIR",
        "dosya": zoom_res["dosya"],
        "boyut": zoom_res["boyut"],
        "orijinal_boyut": zoom_res["orijinal_boyut"],
        "bolge_yuzde": zoom_res["bolge_yuzde"],
        "olcek": zoom_res["olcek"],
        "duzen": zoom_res["duzen"],
        "cikti_klasoru": str(outdir),
        "paneller": ["Orijinal", "CLAHE", "Sauvola"],
        "_mcp_images": [img_blk],
    }

    supheli = str(args.get("supheli_kelime", "") or "").strip()
    if supheli:
        import rasm_ara
        from osmanlica_core import lugatim_url

        is_arabic = bool(_re.search(r"[\u0600-\u06FF]", supheli))
        prev_k = args.get("onceki_kelime") or None
        next_k = args.get("sonraki_kelime") or None
        rres = rasm_ara.search_rasm(
            supheli,
            search_latin=not is_arabic,
            paleo_flexible=is_arabic,
            limit=5,
            prev_word=prev_k if (prev_k and _re.search(r"[\u0600-\u06FF]", str(prev_k))) else None,
            next_word=next_k if (next_k and _re.search(r"[\u0600-\u06FF]", str(next_k))) else None,
            prev_latin=prev_k if (prev_k and not _re.search(r"[\u0600-\u06FF]", str(prev_k))) else None,
            next_latin=next_k if (next_k and not _re.search(r"[\u0600-\u06FF]", str(next_k))) else None,
            script_type=str(args.get("hat_turu") or "genel"),
            belge_turu=args.get("belge_turu") or None,
            fon_kodu=args.get("fon_kodu") or None,
        )
        out["supheli_kelime"] = supheli
        out["rasm_adaylari"] = rres.get("sonuclar", [])[:5]
        out["cevrimici_lugat_url"] = lugatim_url(supheli)
    return out


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "rasm_ara",
        "description": (
            "Noktasız/silik Osmanlıca kelimeleri rasm iskeleti ve paleografik ikizlere göre "
            "268K+ sözlük ve isteğe bağlı yer adları tablosunda arar."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Osmanlıca, rasm veya Latin kelime"},
                "search_places": {"type": "boolean", "default": False},
                "search_latin": {"type": "boolean", "default": False},
                "strip_suffix": {"type": "boolean", "default": True},
                "paleo_flexible": {"type": "boolean", "default": False},
                "limit": {"type": "integer", "default": 20},
                "prev_word": {"type": "string", "description": "Bigram bağlamı için önceki kelime"},
                "next_word": {"type": "string", "description": "Bigram bağlamı için sonraki kelime"},
                "hat_turu": {
                    "type": "string",
                    "enum": ["genel", "rika", "divani", "talik", "nesih", "siyakat", "matbu"],
                    "default": "genel",
                    "description": "Hat türüne özel paleografik karışıklık matrisi",
                },
                "yuzyil": {"type": "integer", "description": "Dönemsel kelime frekansı için yüzyıl (ör. 16, 18, 19)"},
                "prev_latin": {"type": "string", "description": "Latin bigram/trigram bağlamı için önceki kelime"},
                "next_latin": {"type": "string", "description": "Latin bigram/trigram bağlamı için sonraki kelime"},
                "belge_varliklari": {"type": "array", "items": {"type": "string"}, "description": "Belge-içi varlık önbelleği (daha önce kesin okunan şahıs/yer adları)"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "takvim_cevir",
        "description": (
            "Hicrî ve Rûmî tarihleri Milâdî'ye çevirir; ikisi birden verilirse çapraz "
            "tutarlılık kontrolü yapar. 3 haneli yılları (311 -> 1311) destekler."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "hicri": {"type": "string", "description": "Örn: 25 Şevvâl 311"},
                "rumi": {"type": "string", "description": "Örn: 19 Nisan 310"},
                "miladi": {"type": "string", "description": "Örn: 1909-04-03"},
                "metin": {"type": "string", "description": "İçinden tarih ayıklanacak metin"},
            },
        },
    },
    {
        "name": "yer_adi_ara",
        "description": (
            "155K+ Osmanlı yer adı dizininde fonetik varyantlarla (Elmalu -> Elmalı, "
            "Sinob -> Sinop vb.) arama yapar."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "term": {"type": "string", "description": "Yer adı"},
                "birim_filter": {"type": "string", "description": "Örn: kaza, sancak, vilayet, karye"},
                "limit": {"type": "integer", "default": 15},
            },
            "required": ["term"],
        },
    },
    {
        "name": "ibare_ara",
        "description": "54K+ Osmanlıca izâfet ve tamlama ibareleri arasında arama yapar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Aranacak ibare veya kelime"},
                "kategori": {"type": "string", "default": ""},
                "limit": {"type": "integer", "default": 20},
            },
            "required": ["query"],
        },
    },
    {
        "name": "siyakat_coz",
        "description": "Siyâkat rakam dizisini sayıya çevirir, sayıyı siyâkat işaretlerine ayırır veya defter kalemleri ile beyan edilen yekûnu doğrular.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dizi": {"type": "string", "description": "Siyâkat işaret dizisi (örn: hams mie)"},
                "sayi": {"type": "integer", "description": "Siyâkata çevrilecek tam sayı"},
                "kalemler": {"type": "array", "description": "Yekûn doğrulaması için siyâkat kalemleri listesi"},
                "beyan_edilen_yekun": {"description": "Defterdeki beyan edilen toplam (sayı veya siyâkat dizisi)"},
                "birim": {"type": "string", "default": "akçe"},
            },
        },
    },
    {
        "name": "pagexml_iiif_islem",
        "description": "PAGE-XML (2013/2019), ALTO-XML v4 dışa/içe aktarım ve SSRF korumalı IIIF v2/v3 manifest çözümleme aracı.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "islem": {"type": "string", "enum": ["export_pagexml", "import_pagexml", "export_altoxml", "parse_iiif"]},
                "xml_yolu": {"type": "string"},
                "kaynak": {"type": "string", "description": "IIIF manifest dosya yolu, JSON metni veya HTTPS URL"},
                "manifest_json": {"type": "object"},
                "allow_network": {"type": "boolean", "default": False},
                "gorsel_boyut": {"type": "array", "items": {"type": "integer"}},
                "gorsel_adi": {"type": "string", "default": "belge.png"},
                "satirlar": {"type": "array", "items": {"type": "object"}},
                "transkripsiyonlar": {"type": "object"},
                "outdir": {"type": "string"},
            },
            "required": ["islem"],
        },
    },
    {
        "name": "ebced_hesapla",
        "description": "Osmanlıca metnin Ebced-i Kebîr / menkût / mühmel hesabını ve ta'miye adaylarını üretir.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "metin": {"type": "string", "description": "Ebced hesabı yapılacak Osmanlıca mısra/metin"},
                "te_merbuta_val": {"type": "integer", "default": 400},
                "seddeli": {"type": "boolean", "default": False},
                "hedef_yil": {"type": "integer", "description": "İsteğe bağlı hedef Hicrî yıl"},
            },
            "required": ["metin"],
        },
    },
    {
        "name": "olcu_sikke_fon_ara",
        "description": "BOA fon kodlarını, elkâb-ı resmiyyeyi ve Osmanlı ölçü/sikke birimlerini metrik karşılıklarıyla çözümler.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "metin": {"type": "string", "description": "Fon kodu (ŞD), elkâb veya ölçü/sikke içeren metin"},
            },
            "required": ["metin"],
        },
    },
    {
        "name": "bilgi_bankasi_ara",
        "description": "osmanlica_public_kb.db içindeki sozluk, diplomatik_kaliplar, siyakat_ve_rumuzat, rical_kronoloji (isim/alias veya yıl) ve varsa kitap_sayfalari tablolarında arama yapar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sorgu": {"type": "string", "description": "Arama terimi (veya rical için Hicrî/Milâdî yıl)"},
                "tablo": {
                    "type": "string",
                    "enum": ["tumu", "sozluk", "diplomatik", "siyakat", "kitap", "rical"],
                    "default": "tumu",
                },
                "limit": {"type": "integer", "default": 15},
            },
            "required": ["sorgu"],
        },
    },
    {
        "name": "belge_hazirla",
        "description": "Osmanlıca belge görüntüsünü (WEBP, JPEG, PNG, PDF) güvenli çalışma alanında ön-işler (eğim düzeltme, CLAHE, Sauvola, satır numaralandırma, bindirmeli kesitler) ve yapay zekânın doğrudan görebileceği MCP görüntü blokları döndürür.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dosya_yolu": {"type": "string", "description": "Yerel belge dosyasının erişilebilir yolu"},
                "sayfa": {"type": "integer", "default": 0, "description": "PDF ise 0-indeksli sayfa numarası"},
                "dondur": {"type": "number", "description": "İsteğe bağlı ek döndürme açısı (derece)"},
                "outdir": {"type": "string", "description": "İsteğe bağlı güvenli çıktı klasörü"},
                "kesit_ids": {"type": "array", "items": {"type": "string"}, "description": "Görüntülenecek belirli kesit kimlikleri"},
                "max_inline_images": {"type": "integer", "default": 4, "description": "MCP yanıtına eklenecek en fazla görsel bloğu (0..6)"},
                "kayipsiz": {"type": "boolean", "default": False, "description": "True ise JPEG yerine kayıpsız PNG (image/png) döndürür"},
                "oto_yon": {"type": "boolean", "default": False, "description": "True ise 0/90 kaba yönelim düzeltmesi uygular"},
            },
            "required": ["dosya_yolu"],
        },
    },
    {
        "name": "satir_bol",
        "description": "Osmanlıca belgedeki düz veya eğri (sefine) satırları otomatik numaralandırır, tekil satır kesitleri üretir ve sayfalama destekli MCP görüntü blokları döndürür.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dosya_yolu": {"type": "string", "description": "Yerel belge dosyasının erişilebilir yolu"},
                "sayfa": {"type": "integer", "default": 0},
                "kes": {"type": "boolean", "default": True},
                "egri_duzlestir": {"type": "boolean", "default": True},
                "backend": {"type": "string", "enum": ["auto", "opencv", "kraken", "yolo"], "default": "auto"},
                "sutun_algila": {"type": "boolean", "default": True},
                "cift_gorunum": {"type": "boolean", "default": False},
                "poligon_maske": {"type": "boolean", "default": True},
                "hat_turu": {"type": "string", "description": "Varsa hat_atlasi.json kartını yanıta ekler"},
                "satir_baslangic": {"type": "integer", "default": 1, "description": "1-indeksli başlangıç satır numarası"},
                "satir_bitis": {"type": "integer", "description": "1-indeksli bitiş satır numarası"},
                "outdir": {"type": "string"},
                "max_inline_images": {"type": "integer", "default": 4},
                "kayipsiz": {"type": "boolean", "default": False, "description": "True ise JPEG yerine kayıpsız PNG (image/png) döndürür"},
                "oto_yon": {"type": "boolean", "default": False, "description": "True ise 0/90 kaba yönelim düzeltmesi uygular"},
            },
            "required": ["dosya_yolu"],
        },
    },
    {
        "name": "satir_rasm_coz",
        "description": "Bir satırdaki Arap harfli ham kelime dizisini Beam-Search / Viterbi ile tam-eşleşme öncelikli bigram+trigram ve rasm puanlaması kullanarak ortak çözer.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "satir_arapca": {"type": "string"},
                "hat_turu": {"type": "string", "default": "genel"},
                "belge_turu": {"type": "string"},
                "fon_kodu": {"type": "string"},
                "yuzyil": {"type": "integer"},
                "beam_width": {"type": "integer", "default": 12},
                "per_token_k": {"type": "integer", "default": 15},
            },
            "required": ["satir_arapca"],
        },
    },
    {
        "name": "duzeltme_kaydet",
        "description": "Onaylanan bir okuma düzeltmesini (ve isteğe bağlı kelime görsel kesiti ile arşiv künyesini) ayrı ve yazılabilir aktif öğrenme belleğine kaydeder.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dogru_latin": {"type": "string"},
                "yanlis_okuma": {"type": "string", "default": ""},
                "dogru_arapca": {"type": "string", "default": ""},
                "rasm_iskelet": {"type": "string", "default": ""},
                "hat_turu": {"type": "string", "default": "genel"},
                "prev_latin": {"type": "string", "default": ""},
                "next_latin": {"type": "string", "default": ""},
                "notlar": {"type": "string", "default": ""},
                "gorsel_yolu": {"type": "string", "description": "Gerçek kelime/satır görsel yolu (kayıpsız kesit saklanır)"},
                "bbox_yuzde": {"type": "array", "items": {"type": "number"}, "description": "[x1, y1, x2, y2] yüzdelik kırpma kutusu"},
                "belge_id": {"type": "string"},
                "belge_turu": {"type": "string"},
                "fon_kodu": {"type": "string"},
                "tarih_donem": {"type": "string"},
                "uzman_onayi": {"type": "boolean", "default": False, "description": "Varsayılan false (kendi tahminini öğrenmeme koruması); true ise uzman_kimligi zorunludur"},
                "uzman_kimligi": {"type": "string", "default": "", "description": "uzman_onayi=true için doğrulayan uzman kimliği"},
                "kaynak_lisans": {"type": "string", "default": "private_local"},
                "transkripsiyon_standardi": {"type": "string", "default": "akademik_genel", "description": "Transkripsiyon standardı (ör. akademik_genel, BOA, TDV)"},
                "veri_kullanim_izni": {"type": "string", "default": "local_only", "description": "Veri kullanım izni (local_only, local_training_only, research_export, public_cc_by)"},
                "izin_onayi": {"type": "boolean", "default": False, "description": "local_only dışındaki bir izne yükseltme için açık izin onayı (uzman_onayi'dan ayrıdır)"},
                "izin_yetkilisi": {"type": "string", "default": "", "description": "izin_onayi=true için izni veren yetkili kimliği"},
            },
            "required": ["dogru_latin"],
        },
    },
    {
        "name": "gorsel_kelime_ara",
        "description": "Görsel paleografya bankasında kelime, rasm, hat türü, fon kodu veya dHash görsel benzerliğiyle daha önce doğrulanmış gerçek el yazısı kelime kesitlerini getirir.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sorgu_latin": {"type": "string", "default": ""},
                "sorgu_arapca": {"type": "string", "default": ""},
                "rasm_iskelet": {"type": "string", "default": ""},
                "hat_turu": {"type": "string", "default": ""},
                "fon_kodu": {"type": "string", "default": ""},
                "gorsel_yolu": {"type": "string", "default": ""},
                "sadece_onayli": {"type": "boolean", "default": True},
                "limit": {"type": "integer", "default": 6},
                "max_inline_images": {"type": "integer", "default": 4},
                "kayipsiz": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "satir_htr_oku",
        "description": "Yapılandırılmışsa yerel uzman HTR modeliyle (OttomanNLP/Azra-1-Mini-0.8b veya Kraken) satırı okur, kelime bazlı güven-kapılı çıktı ve isteğe bağlı Beam-Search rasm çözümü üretir.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dosya_yolu": {"type": "string"},
                "hat_turu": {"type": "string", "default": "genel"},
                "guven_esigi": {"type": "number", "default": 0.65},
                "backend": {"type": "string", "enum": ["auto", "azra", "qwen_lora", "churro", "kraken"], "default": "auto"},
                "cihaz": {"type": "string", "enum": ["auto", "mps", "cpu", "cuda"], "default": "auto"},
                "rasm_coz": {"type": "boolean", "default": True},
            },
            "required": ["dosya_yolu"],
        },
    },
    {
        "name": "metin_dogrula",
        "description": "Transkripsiyon metnini sözlük/OOV (çift yönlü bigram + benzerlik), morfoloji ve ricâl/tarih tutarlılığı açısından doğrular; iki okuma verilirse kelime düzeyinde konsensüs hizalar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "metin": {"type": "string", "description": "Doğrulanacak transkripsiyon metni"},
                "okuma_a": {"type": "string", "description": "Çift okuma konsensüs için 1. okuma"},
                "okuma_b": {"type": "string", "description": "Çift okuma konsensüs için 2. okuma"},
                "okumalar": {"type": "array", "description": "N-yönlü (2..N model) konsensüs oylaması için okumalar listesi"},
                "hicri_yil": {"type": "integer", "description": "Kronoloji tutarlılık kontrolü için Hicrî yıl"},
                "sinirsel_ner": {"type": "boolean", "default": False, "description": "İsteğe bağlı Helsinki ota-mdeberta-v3-base-ner varlık tanıma"},
                "sinirsel_sirala": {"type": "boolean", "default": False, "description": "İsteğe bağlı Helsinki ota-roberta MLM ile görsel-kanıt korumalı OOV aday sıralama"},
                "belge_turu": {"type": "string", "default": "", "description": "Kadı sicili/şer'iyye metinlerinde kadisicilleri modelini seçmek için"},
            },
        },
    },
    {
        "name": "bolge_yakinlastir",
        "description": "Belirli bir belge veya satır bölgesini 1.5x–4x büyütüp Orijinal + CLAHE + Sauvola 3'lü panel (triptych) olarak döndürür; şüpheli kelime verilirse rasm adaylarını da ekler.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dosya_yolu": {"type": "string", "description": "Yerel belge veya satır kesiti dosya yolu"},
                "x1_yuzde": {"type": "number", "default": 0},
                "y1_yuzde": {"type": "number", "default": 0},
                "x2_yuzde": {"type": "number", "default": 100},
                "y2_yuzde": {"type": "number", "default": 100},
                "sayfa": {"type": "integer", "default": 0},
                "olcek": {"type": "number", "default": 3.0},
                "outdir": {"type": "string"},
                "kayipsiz": {"type": "boolean", "default": False, "description": "True ise JPEG yerine kayıpsız PNG (image/png) döndürür"},
                "oto_yon": {"type": "boolean", "default": False, "description": "True ise 0/90 kaba yönelim düzeltmesi uygular"},
                "supheli_kelime": {"type": "string"},
                "onceki_kelime": {"type": "string"},
                "sonraki_kelime": {"type": "string"},
                "hat_turu": {"type": "string", "default": "genel"},
                "belge_turu": {"type": "string"},
                "fon_kodu": {"type": "string"},
            },
            "required": ["dosya_yolu"],
        },
    },
]

TOOL_HANDLERS = {
    "rasm_ara": tool_rasm_ara,
    "satir_rasm_coz": tool_satir_rasm_coz,
    "duzeltme_kaydet": tool_duzeltme_kaydet,
    "gorsel_kelime_ara": tool_gorsel_kelime_ara,
    "satir_htr_oku": tool_satir_htr_oku,
    "takvim_cevir": tool_takvim_cevir,
    "yer_adi_ara": tool_yer_adi_ara,
    "ibare_ara": tool_ibare_ara,
    "siyakat_coz": tool_siyakat_coz,
    "pagexml_iiif_islem": tool_pagexml_iiif_islem,
    "ebced_hesapla": tool_ebced_hesapla,
    "olcu_sikke_fon_ara": tool_olcu_sikke_fon_ara,
    "bilgi_bankasi_ara": tool_bilgi_bankasi_ara,
    "belge_hazirla": tool_belge_hazirla,
    "satir_bol": tool_satir_bol,
    "metin_dogrula": tool_metin_dogrula,
    "bolge_yakinlastir": tool_bolge_yakinlastir,
}


def _send(msg: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _parse_semver(ver: str) -> tuple:
    import re as _re
    nums = [int(x) for x in _re.findall(r"\d+", str(ver or ""))]
    return tuple((nums + [0, 0, 0, 0])[:4])


def _get_runtime_report() -> Dict[str, Any]:
    ver = __import__("osmanlica_core").get_version(SCRIPT_DIR)
    db_path = _resolve_db_path()
    profile = os.environ.get("OSMANLICA_PROFILE", "").strip()
    if not profile:
        profile = "public_local" if os.environ.get("OSMANLICA_PUBLIC_ONLY", "").strip() in ("1", "true", "yes") else "private_local"
    return {
        "version": ver,
        "db_profile": profile,
        "db_path": str(db_path) if db_path else None,
        "tool_count": len(TOOLS),
        "tools": [t["name"] for t in TOOLS],
        "lossless_default": os.environ.get("OSMANLICA_MCP_LOSSLESS", "").strip().lower() in ("1", "true", "yes"),
    }


def _handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    # Bildirimler (id yok) cevap gerektirmez
    if req_id is None:
        return None

    if method == "initialize":
        proto = params.get("protocolVersion") or "2024-11-05"
        rpt = _get_runtime_report()
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "osmanlica-uzmani-mcp",
                    "version": rpt["version"],
                    "toolCount": rpt["tool_count"],
                    "dbProfile": rpt["db_profile"],
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        handler = TOOL_HANDLERS.get(name)
        if handler is None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Bilinmeyen araç: {name}"},
            }
        try:
            raw_payload = handler(arguments)
            mcp_images: List[Dict[str, Any]] = []
            if isinstance(raw_payload, dict) and "_mcp_images" in raw_payload:
                mcp_images = list(raw_payload.pop("_mcp_images") or [])
            payload = _to_jsonable(raw_payload)
            content_blocks: List[Dict[str, Any]] = [
                {
                    "type": "text",
                    "text": json.dumps(payload, ensure_ascii=False, indent=2),
                }
            ]
            for img_blk in mcp_images:
                if isinstance(img_blk, dict) and img_blk.get("type") == "image" and img_blk.get("data"):
                    content_blocks.append(
                        {
                            "type": "image",
                            "data": img_blk["data"],
                            "mimeType": img_blk.get("mimeType", "image/jpeg"),
                        }
                    )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": content_blocks,
                    "isError": isinstance(raw_payload, dict) and bool(raw_payload.get("error")),
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {
                                    "error": f"{type(exc).__name__}: {exc}",
                                    "kesin_okuma_yapma": True,
                                },
                                ensure_ascii=False,
                            ),
                        }
                    ],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Desteklenmeyen metot: {method}"},
    }


def main() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    rpt = _get_runtime_report()
    min_ver = os.environ.get("OSMANLICA_MIN_VERSION", "").strip()
    if min_ver and _parse_semver(rpt["version"]) < _parse_semver(min_ver):
        sys.stderr.write(
            json.dumps(
                {
                    "error": "eski_mcp_surumu",
                    "active_version": rpt["version"],
                    "required_min_version": min_ver,
                    "db_profile": rpt["db_profile"],
                },
                ensure_ascii=False,
            )
            + "\n"
        )
        sys.stderr.flush()
        sys.exit(2)

    sys.stderr.write(json.dumps({"event": "mcp_startup", **rpt}, ensure_ascii=False) + "\n")
    sys.stderr.flush()

    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError as exc:
            _send(
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"JSON ayrıştırma hatası: {exc}"},
                }
            )
            continue

        if isinstance(req, dict):
            resp = _handle_request(req)
            if resp is not None:
                _send(resp)


if __name__ == "__main__":
    main()
