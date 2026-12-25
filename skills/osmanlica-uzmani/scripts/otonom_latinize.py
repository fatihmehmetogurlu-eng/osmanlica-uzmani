#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Otonom Osmanlıca Klasör & Dosya Yan-Yana Latinizasyon Motoru (otonom_latinize.py)

Gösterilen bir görsel, tek/çok sayfalı PDF veya tüm klasörü tarar;
orijinal dosyaya hiç dokunmadan hemen yanına:
  - <dosya_kok>.latinize.md          (6 başlıklı tam akademik rapor)
  - <dosya_kok>.latinize.txt         (Doğrudan kopyalanabilir saf Latinize metin)
  - <dosya_kok>.karsilastirmali.pdf  (--karsilastirmali-pdf: Sol görsel / Sağ Latinize metin)
  - <dosya_kok>.aranabilir.pdf       (--aranabilir-pdf: Görünmez metin katmanlı aranabilir PDF)
ve klasör köküne:
  - _KLASOR_KATALOGU.md & _KLASOR_KATALOGU.csv
üretir; tüm kayıtları yazılabilir osmanlica_arsiv.db kataloğuna işler.

Kullanım:
  python3 otonom_latinize.py <dosya_veya_klasor> --hazirla
  python3 otonom_latinize.py <dosya_veya_klasor> --otonom --karsilastirmali-pdf --aranabilir-pdf
  python3 otonom_latinize.py <dosya_veya_klasor> --derle-cikti <dosya_yolu> --rapor-dosyasi <rapor.md>
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import textwrap
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent.parent
WEB_APP_DIR = ROOT_DIR / "web_app"
sys.path.insert(0, str(SCRIPT_DIR))
if WEB_APP_DIR.exists():
    sys.path.insert(0, str(WEB_APP_DIR))

from PIL import Image, ImageOps
from belge_hazirla import (
    apply_clahe,
    apply_sauvola,
    create_paleographic_crops,
    detect_and_deskew,
    extract_seal_crop,
    has_diagonal_margin_text,
    load_image,
)
from olcu_sikke_fon import resolve_boa_fon, resolve_elkab, convert_ottoman_units

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    from archive_db import init_archive_db, upsert_katalog_belge, get_archive_conn
    HAS_ARCHIVE_DB = True
except Exception:
    HAS_ARCHIVE_DB = False

SUPPORTED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp"}
SUPPORTED_EXTS = SUPPORTED_IMAGE_EXTS | {".pdf"}

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
]


def _pick_unicode_font() -> Optional[str]:
    for fp in FONT_CANDIDATES:
        if os.path.exists(fp):
            return fp
    return None


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def discover_files(target: Path, recursive: bool = True) -> List[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() in SUPPORTED_EXTS else []
    files: List[Path] = []
    iterator = target.rglob("*") if recursive else target.glob("*")
    for p in sorted(iterator):
        if not p.is_file():
            continue
        # Kendi ürettiğimiz yan-yana PDF/dosyaları atla
        if any(p.name.endswith(sfx) for sfx in (".karsilastirmali.pdf", ".aranabilir.pdf", ".latinize.md", ".latinize.txt")):
            continue
        if any(part.startswith(".") or part == "_hazirlik_kesitleri" for part in p.parts):
            continue
        if p.suffix.lower() in SUPPORTED_EXTS:
            files.append(p)
    return files


def extract_plain_latin_text(markdown_report: str) -> str:
    """6 başlıklı Markdown rapordan saf, temiz ve doğrudan kopyalanabilir Latinize metni ayıklar."""
    lines = (markdown_report or "").splitlines()
    # Önce 'Çeviriyazı' / 'Transkripsiyon' bölümünü bul
    start_idx = None
    for i, ln in enumerate(lines):
        if re.search(r"çeviriyaz|transkripsiyon", ln, flags=re.IGNORECASE) and ln.lstrip().startswith("#"):
            start_idx = i + 1
            break
    body_lines = []
    if start_idx is not None:
        for ln in lines[start_idx:]:
            if ln.lstrip().startswith("## ") or ln.lstrip().startswith("### 4.") or ln.lstrip().startswith("**4."):
                break
            body_lines.append(ln)
    else:
        body_lines = lines

    cleaned = []
    for ln in body_lines:
        s = re.sub(r"\*\*([^*]+)\*\*", r"\1", ln)
        s = re.sub(r"`([^`]+)`", r"\1", s)
        cleaned.append(s)
    return "\n".join(cleaned).strip() + "\n"


def parse_catalog_meta(file_path: Path, markdown_report: str) -> Dict[str, str]:
    fon_hits = resolve_boa_fon(f"{file_path.name}\n{markdown_report[:1200]}")
    fon_kodu = fon_hits[0]["fon_kodu"] if fon_hits else ""
    supheli = len(re.findall(r"\[\?\]|\[okunamad[ıi]\]", markdown_report, flags=re.IGNORECASE))

    def _grab(pattern: str) -> str:
        m = re.search(pattern, markdown_report, flags=re.IGNORECASE)
        return re.sub(r"\*\*|`", "", m.group(1)).strip()[:240] if m else ""

    belge_turu = _grab(r"Belge T[üu]r[üu]\s*[:\-]\s*(.+)") or _grab(r"Diplomatik T[üu]r[üu]\s*[:\-]\s*(.+)") or "Arşiv Belgesi"
    hat_turu = _grab(r"Hat T[üu]r[üu]\s*[:\-]\s*(.+)") or "Rik'a"
    tarih_hr = _grab(r"Hicr[îi]\s*[:\-]\s*(.+)") or _grab(r"T[âa]r[îi]h\s*[:\-]\s*(.+)")
    tarih_mil = _grab(r"Mil[âa]d[îi]\s*[:\-]\s*(.+)")
    ozet = _grab(r"Konu\s*[:\-]\s*(.+)")
    return {
        "fon_kodu": fon_kodu,
        "belge_turu": belge_turu,
        "hat_turu": hat_turu,
        "tarih_hicri_rumi": tarih_hr,
        "tarih_miladi": tarih_mil,
        "ozet": ozet,
        "supheli_sayisi": str(supheli),
    }


def write_sidecar_outputs(
    src_path: Path,
    markdown_report: str,
    make_compare_pdf: bool = False,
    make_searchable_pdf: bool = False,
) -> Dict[str, str]:
    """Orijinal dosyanın hemen yanına .latinize.md, .latinize.txt ve isteğe bağlı PDF'leri yazar."""
    stem = src_path.with_suffix("")
    md_path = Path(f"{stem}.latinize.md")
    txt_path = Path(f"{stem}.latinize.txt")

    md_path.write_text(markdown_report.strip() + "\n", encoding="utf-8")
    plain_text = extract_plain_latin_text(markdown_report)
    txt_path.write_text(plain_text, encoding="utf-8")

    outputs = {"md": str(md_path), "txt": str(txt_path)}

    if make_compare_pdf and fitz is not None:
        comp_path = Path(f"{stem}.karsilastirmali.pdf")
        _build_side_by_side_pdf(src_path, plain_text, comp_path)
        outputs["karsilastirmali_pdf"] = str(comp_path)

    if make_searchable_pdf and fitz is not None:
        srch_path = Path(f"{stem}.aranabilir.pdf")
        _build_searchable_pdf(src_path, plain_text, srch_path)
        outputs["aranabilir_pdf"] = str(srch_path)

    return outputs


def _build_side_by_side_pdf(src_path: Path, plain_text: str, out_path: Path) -> None:
    doc = fitz.open()
    page_w, page_h = 842, 595  # A4 Yatay
    page = doc.new_page(width=page_w, height=page_h)

    # Sol sütun: Belge görseli
    img_pil = load_image(str(src_path), page_num=0)
    buf = io.BytesIO()
    img_pil.save(buf, format="JPEG", quality=85)
    left_rect = fitz.Rect(20, 20, 410, page_h - 20)
    page.insert_image(left_rect, stream=buf.getvalue(), keep_proportion=True)

    # Sağ sütun: Latinize metin
    font_file = _pick_unicode_font()
    right_rect = fitz.Rect(425, 24, page_w - 20, page_h - 20)
    header = f"LATİNİZE ÇEVİRİYAZI — {src_path.name}\n" + ("─" * 44) + "\n\n"
    full_txt = header + plain_text
    if font_file:
        page.insert_font(fontname="trfont", fontfile=font_file)
        page.insert_textbox(right_rect, full_txt, fontsize=8.8, fontname="trfont", color=(0.1, 0.1, 0.12))
    else:
        page.insert_textbox(right_rect, full_txt, fontsize=8.8, color=(0.1, 0.1, 0.12))

    try:
        doc.subset_fonts()
    except Exception:
        pass
    doc.save(str(out_path), deflate=True, garbage=3)
    doc.close()


def _build_searchable_pdf(src_path: Path, plain_text: str, out_path: Path) -> None:
    out_doc = fitz.open()
    font_file = _pick_unicode_font()
    if src_path.suffix.lower() == ".pdf":
        src_doc = fitz.open(str(src_path))
        out_doc.insert_pdf(src_doc)
        src_doc.close()
    else:
        img_pil = load_image(str(src_path), page_num=0)
        buf = io.BytesIO()
        img_pil.save(buf, format="JPEG", quality=88)
        p = out_doc.new_page(width=img_pil.width, height=img_pil.height)
        p.insert_image(p.rect, stream=buf.getvalue())

    # İlk sayfaya görünmez (render_mode=3) Latinize metin katmanı göm
    if len(out_doc) > 0:
        p0 = out_doc[0]
        if font_file:
            p0.insert_font(fontname="trhidden", fontfile=font_file)
            p0.insert_textbox(p0.rect, plain_text, fontsize=10, fontname="trhidden", render_mode=3)
        else:
            p0.insert_textbox(p0.rect, plain_text, fontsize=10, render_mode=3)

    try:
        out_doc.subset_fonts()
    except Exception:
        pass
    out_doc.save(str(out_path), deflate=True, garbage=3)
    out_doc.close()


def update_folder_catalog(folder: Path, entries: List[Dict[str, str]]) -> Tuple[Path, Path]:
    md_path = folder / "_KLASOR_KATALOGU.md"
    csv_path = folder / "_KLASOR_KATALOGU.csv"

    md_lines = [
        f"# Klasör Arşiv Kataloğu — `{folder.name}`",
        "",
        f"Toplam Belge: **{len(entries)}**",
        "",
        "| Dosya | Fon | Belge Türü | Hat | Tarih (Hicrî/Rûmî) | Milâdî | Şüpheli `[?]` | Çıktılar |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :--- |",
    ]
    for e in entries:
        md_lines.append(
            f"| `{e.get('dosya', '')}` | {e.get('fon_kodu', '') or '-'} | {e.get('belge_turu', '')} | "
            f"{e.get('hat_turu', '')} | {e.get('tarih_hicri_rumi', '') or '-'} | "
            f"{e.get('tarih_miladi', '') or '-'} | {e.get('supheli_sayisi', '0')} | "
            f"`{Path(e.get('md', '')).name}`, `{Path(e.get('txt', '')).name}` |"
        )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["dosya", "fon_kodu", "belge_turu", "hat_turu", "tarih_hicri_rumi", "tarih_miladi", "ozet", "supheli_sayisi", "md", "txt"],
        )
        writer.writeheader()
        for e in entries:
            writer.writerow({k: e.get(k, "") for k in writer.fieldnames})

    return md_path, csv_path


def prepare_folder_manifest(target: Path, recursive: bool = True, force: bool = False) -> dict:
    """
    Antigravity Doğrudan Ajan Modu (--hazirla):
    Ek API anahtarı olmadan klasördeki belgeleri tarar, zaten işlenenleri atlar,
    kalan belgelerin kesitlerini ve BOA fon ipuçlarını hazırlar.
    """
    files = discover_files(target, recursive=recursive)
    base_folder = target if target.is_dir() else target.parent
    work_root = base_folder / "_hazirlik_kesitleri"

    pending = []
    skipped = []
    for fp in files:
        sidecar_md = Path(f"{fp.with_suffix('')}.latinize.md")
        sha = file_sha256(fp)
        if sidecar_md.exists() and not force:
            skipped.append({"dosya": str(fp), "durum": "atlandi_mevcut", "latinize_md": str(sidecar_md)})
            continue

        page_count = 1
        if fp.suffix.lower() == ".pdf" and fitz is not None:
            d = fitz.open(str(fp))
            page_count = len(d)
            d.close()

        f_dir = work_root / fp.stem
        f_dir.mkdir(parents=True, exist_ok=True)
        img = load_image(str(fp), page_num=0)
        deskewed, angle = detect_and_deskew(img)
        has_diag = has_diagonal_margin_text(deskewed)
        crops = create_paleographic_crops(deskewed, deskew_angle=angle)
        saved_crops = []
        for c in crops:
            if c["id"] in ("07_capraz_derkenar_arti55", "08_ters_capraz_eksi55") and not has_diag:
                continue
            out_p = f_dir / f"{c['id']}.jpg"
            c["image"].save(out_p, "JPEG", quality=86)
            saved_crops.append(str(out_p))

        fon_hits = resolve_boa_fon(fp.name)
        pending.append(
            {
                "dosya": str(fp),
                "sha256": sha,
                "sayfa_sayisi": page_count,
                "egim_acisi": round(angle, 2),
                "capraz_derkenar_tespiti": has_diag,
                "boa_fon_ipucu": fon_hits[0] if fon_hits else None,
                "kesitler": saved_crops,
            }
        )

    return {
        "hedef": str(target),
        "toplam_dosya": len(files),
        "islenecek": len(pending),
        "atlanan": len(skipped),
        "bekleyenler": pending,
        "atlananlar": skipped,
    }


def run_autonomous_api_batch(
    target: Path,
    recursive: bool = True,
    force: bool = False,
    daily_limit: int = 100,
    model_name: str = "gemini-2.5-flash",
    reading_mode: str = "tam_6_baslik",
    make_compare_pdf: bool = False,
    make_searchable_pdf: bool = False,
) -> dict:
    """Bağımsız Gemini API Kuyruk Modu (--otonom)."""
    import app as web_app

    cfg = web_app.load_config()
    api_key = (os.environ.get("GEMINI_API_KEY") or cfg.get("gemini_api_key") or "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY bulunamadı. Ortam değişkeni veya web portalı ayarlarından ekleyin.")

    if HAS_ARCHIVE_DB:
        init_archive_db(kb_db_path=web_app.DB_PATH)

    files = discover_files(target, recursive=recursive)
    base_folder = target if target.is_dir() else target.parent
    catalog_entries = []
    context_notes: List[str] = []
    processed = 0
    skipped = 0

    for fp in files:
        if processed >= daily_limit:
            print(f"[LİMİT] Günlük limit ({daily_limit}) doldu; sonraki çalıştırmada kaldığı yerden devam edilir.")
            break

        sidecar_md = Path(f"{fp.with_suffix('')}.latinize.md")
        sha = file_sha256(fp)
        if sidecar_md.exists() and not force:
            skipped += 1
            meta = parse_catalog_meta(fp, sidecar_md.read_text(encoding="utf-8", errors="ignore"))
            catalog_entries.append({"dosya": fp.name, **meta, "md": str(sidecar_md), "txt": str(Path(f"{fp.with_suffix('')}.latinize.txt"))})
            continue

        page_count = 1
        if fp.suffix.lower() == ".pdf" and fitz is not None:
            d = fitz.open(str(fp))
            page_count = len(d)
            d.close()

        page_reports = []
        for pno in range(page_count):
            if processed >= daily_limit:
                break
            img = load_image(str(fp), page_num=pno)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=90)
            crops, lines = web_app.preprocess_archival_document(buf.getvalue(), return_lines=True)
            ctx_hint = ""
            if context_notes:
                ctx_hint = "Aynı klasör/gömlekte önceki belgelerden doğrulanan bağlam ipuçları: " + " | ".join(context_notes[-5:])

            report_md, _ = web_app.analyze_with_gemini(
                crops,
                ctx_hint,
                api_key,
                model_name=model_name,
                reading_mode=reading_mode,
                interactive_lines=lines,
                filename=fp.name,
                enable_line_zoom=True,
            )
            header = f"## Sayfa {pno + 1} / {page_count}\n\n" if page_count > 1 else ""
            page_reports.append(header + report_md)
            processed += 1

        full_report = "\n\n---\n\n".join(page_reports)
        outs = write_sidecar_outputs(fp, full_report, make_compare_pdf=make_compare_pdf, make_searchable_pdf=make_searchable_pdf)
        meta = parse_catalog_meta(fp, full_report)
        if meta.get("fon_kodu") or meta.get("tarih_hicri_rumi"):
            context_notes.append(f"{fp.name}: fon={meta['fon_kodu']}, tarih={meta['tarih_hicri_rumi']}")

        catalog_entries.append({"dosya": fp.name, **meta, **outs})
        if HAS_ARCHIVE_DB:
            upsert_katalog_belge(
                {
                    "sha256": sha,
                    "dosya_adi": fp.name,
                    "dosya_yolu": str(fp),
                    "baslik": fp.stem,
                    "belge_turu": meta["belge_turu"],
                    "hat_turu": meta["hat_turu"],
                    "fon_kodu": meta["fon_kodu"],
                    "tarih_hicri_rumi": meta["tarih_hicri_rumi"],
                    "tarih_miladi": meta["tarih_miladi"],
                    "transkripsiyon": extract_plain_latin_text(full_report)[:6000],
                    "gunumuz_turkcesi": meta["ozet"],
                    "supheli_sayisi": int(meta["supheli_sayisi"]),
                    "tam_rapor_md": full_report,
                }
            )
        print(f"[TAMAM] {fp.name} -> {Path(outs['md']).name}")

    cat_md, cat_csv = update_folder_catalog(base_folder, catalog_entries)
    return {
        "islenen_sayfa": processed,
        "atlanan_dosya": skipped,
        "katalog_md": str(cat_md),
        "katalog_csv": str(cat_csv),
    }


def main():
    parser = argparse.ArgumentParser(description="Otonom Osmanlıca Klasör & Dosya Yan-Yana Latinizasyon Motoru")
    parser.add_argument("hedef", help="Osmanlıca görsel, PDF veya klasör yolu")
    parser.add_argument("--hazirla", action="store_true", help="Antigravity modu: Kesitleri ve manifest.json hazırla (API harcamaz)")
    parser.add_argument("--otonom", action="store_true", help="Bağımsız Gemini API kuyruk moduyla tümünü oku")
    parser.add_argument("--derle-cikti", default="", help="Verilen rapor dosyasından orijinalin yanına .latinize.md/.txt/(pdf) üret")
    parser.add_argument("--rapor-dosyasi", default="", help="--derle-cikti için Markdown rapor dosyası yolu")
    parser.add_argument("--karsilastirmali-pdf", action="store_true", help="Sol görsel / sağ Latinize metin PDF üret")
    parser.add_argument("--aranabilir-pdf", action="store_true", help="Görünmez metin katmanlı aranabilir PDF üret")
    parser.add_argument("--no-recursive", action="store_true", help="Alt klasörleri tarama")
    parser.add_argument("--zorla", action="store_true", help="Yanında .latinize.md olsa bile yeniden işle")
    parser.add_argument("--gunluk-limit", type=int, default=100, help="Otonom API modunda günlük maksimum sayfa")
    parser.add_argument("--model", default="gemini-2.5-flash", help="Kullanılacak Gemini modeli")
    parser.add_argument("--mod", default="tam_6_baslik", help="Çözümleme modu")
    args = parser.parse_args()

    target = Path(args.hedef).expanduser().resolve()
    if not target.exists():
        print(f"Hata: Hedef bulunamadı: {target}", file=sys.stderr)
        sys.exit(1)

    if args.derle_cikti:
        src = Path(args.derle_cikti).expanduser().resolve()
        rep = Path(args.rapor_dosyasi).expanduser().resolve().read_text(encoding="utf-8")
        outs = write_sidecar_outputs(
            src,
            rep,
            make_compare_pdf=args.karsilastirmali_pdf,
            make_searchable_pdf=args.aranabilir_pdf,
        )
        print(json.dumps(outs, ensure_ascii=False, indent=2))
        return

    if args.otonom:
        res = run_autonomous_api_batch(
            target,
            recursive=not args.no_recursive,
            force=args.zorla,
            daily_limit=args.gunluk_limit,
            model_name=args.model,
            reading_mode=args.mod,
            make_compare_pdf=args.karsilastirmali_pdf,
            make_searchable_pdf=args.aranabilir_pdf,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    # Varsayılan veya --hazirla
    res = prepare_folder_manifest(target, recursive=not args.no_recursive, force=args.zorla)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
