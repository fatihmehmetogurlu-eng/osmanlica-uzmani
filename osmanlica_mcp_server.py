#!/usr/bin/env python3
"""
Osmanlıca Uzmanı — Sıfır Bağımlılıklı Stdio MCP Sunucusu (JSON-RPC 2.0)

Gemini CLI, Claude Desktop ve diğer MCP istemcileri için 8 yerel Osmanlıca aracı sunar.
Yalnızca Python 3 standart kütüphanesi kullanır.
"""
import dataclasses
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent


def _resolve_db_path() -> Optional[Path]:
    from osmanlica_core import resolve_kb_path
    try:
        p = resolve_kb_path(profile="public_local", base_dir=SCRIPT_DIR)
        return p if p.is_file() else None
    except PermissionError:
        raise


def _resolve_scripts_dir() -> Optional[Path]:
    candidates = [
        SCRIPT_DIR if (SCRIPT_DIR / "rasm_ara.py").is_file() else None,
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
    conn = open_kb_readonly(profile="public_local", base_dir=SCRIPT_DIR)
    conn.row_factory = sqlite3.Row
    return conn


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
    ).fetchone()
    return row is not None


# --- Araç Uygulamaları (8 Araç) ---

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
    )
    if isinstance(_res, dict):
        _res.setdefault("cevrimici_lugat_url", lugatim_url(query))
    return _res


def tool_takvim_cevir(args: Dict[str, Any]) -> Any:
    import takvim_cevir

    hicri = str(args.get("hicri", "")).strip()
    rumi = str(args.get("rumi", "")).strip()
    metin = str(args.get("metin", "")).strip()

    if metin and not hicri and not rumi:
        return {"tespit_edilen_tarihler": takvim_cevir.extract_dates_from_text(metin)}

    result: Dict[str, Any] = {}
    h_iso = None
    r_iso = None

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
        return {"error": "hicri, rumi veya metin parametrelerinden en az biri gerekli."}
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

    dizi = str(args.get("dizi", "")).strip()
    sayi = args.get("sayi")
    if sayi is not None and str(sayi).strip() != "":
        n = int(sayi)
        return siyakat.yaz(n)
    if not dizi:
        return {"error": "dizi veya sayi parametresi gerekli."}
    return siyakat.siyakat_coz(dizi)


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
    finally:
        conn.close()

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
        "description": "Siyâkat rakam dizisini sayıya çevirir veya bir tam sayıyı siyâkat işaretlerine ayırır.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dizi": {"type": "string", "description": "Siyâkat işaret dizisi (örn: hams mie)"},
                "sayi": {"type": "integer", "description": "Siyâkata çevrilecek tam sayı"},
            },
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
        "description": "osmanlica_public_kb.db içindeki sozluk, diplomatik_kaliplar, siyakat_ve_rumuzat ve varsa kitap_sayfalari tablolarında arama yapar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sorgu": {"type": "string", "description": "Arama terimi"},
                "tablo": {
                    "type": "string",
                    "enum": ["tumu", "sozluk", "diplomatik", "siyakat", "kitap"],
                    "default": "tumu",
                },
                "limit": {"type": "integer", "default": 15},
            },
            "required": ["sorgu"],
        },
    },
]

TOOL_HANDLERS = {
    "rasm_ara": tool_rasm_ara,
    "takvim_cevir": tool_takvim_cevir,
    "yer_adi_ara": tool_yer_adi_ara,
    "ibare_ara": tool_ibare_ara,
    "siyakat_coz": tool_siyakat_coz,
    "ebced_hesapla": tool_ebced_hesapla,
    "olcu_sikke_fon_ara": tool_olcu_sikke_fon_ara,
    "bilgi_bankasi_ara": tool_bilgi_bankasi_ara,
}


def _send(msg: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    # Bildirimler (id yok) cevap gerektirmez
    if req_id is None:
        return None

    if method == "initialize":
        proto = params.get("protocolVersion") or "2024-11-05"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "osmanlica-uzmani-mcp",
                    "version": __import__("osmanlica_core").get_version(SCRIPT_DIR),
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
            payload = _to_jsonable(handler(arguments))
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(payload, ensure_ascii=False, indent=2),
                        }
                    ],
                    "isError": False,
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
                                {"error": f"{type(exc).__name__}: {exc}"},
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
