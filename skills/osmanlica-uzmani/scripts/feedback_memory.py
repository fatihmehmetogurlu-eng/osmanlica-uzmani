#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Aktif Öğrenme, Doğrulanmış Düzeltme ve Görsel Paleografya Hafızası (feedback_memory.py — v2.9.0)

`osmanlica_kb.db` daima salt-okunur kalır. Kullanıcı veya uzman tarafından onaylanan
okuma düzeltmeleri ve gerçek el yazısı kelime kesitleri ayrı, yazılabilir bir SQLite
dosyasında tutulur:
  - `OSMANLICA_FEEDBACK_DB` ortam değişkeni (varsa)
  - Varsayılan: `~/.osmanlica_uzmani/feedback.db`

v2.9.0:
  - Geriye dönük uyumlu şema göçü (`kelime_gorsel_yolu`, `gorsel_phash`, `belge_id`,
    `belge_turu`, `fon_kodu`, `tarih_donem`, `bbox_json`, `uzman_onayi`, `kaynak_lisans`)
  - Kendi tahminini öğrenme koruması (`uzman_onayi=1` olmayan kayıtlar boost ve eğitim dışıdır)
  - `search_visual_examples()` ile rasm/hat/fon + dHash görsel benzerlik araması
  - `export_htr_dataset()` ile OttoArch-Gold uyumlu eğitim JSONL dışa aktarımı
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_MIGRATION_COLUMNS = (
    ("kelime_gorsel_yolu", "TEXT DEFAULT ''"),
    ("gorsel_phash", "TEXT DEFAULT ''"),
    ("belge_id", "TEXT DEFAULT ''"),
    ("belge_turu", "TEXT DEFAULT ''"),
    ("fon_kodu", "TEXT DEFAULT ''"),
    ("tarih_donem", "TEXT DEFAULT ''"),
    ("bbox_json", "TEXT DEFAULT ''"),
    ("uzman_onayi", "INTEGER DEFAULT 0"),
    ("uzman_kimligi", "TEXT DEFAULT ''"),
    ("onay_tarihi", "TEXT DEFAULT ''"),
    ("kaynak_lisans", "TEXT DEFAULT 'private_local'"),
)


def default_feedback_db_path() -> Path:
    env_p = os.environ.get("OSMANLICA_FEEDBACK_DB", "").strip()
    if env_p:
        return Path(env_p).expanduser().resolve()
    return (Path.home() / ".osmanlica_uzmani" / "feedback.db").resolve()


def _migrate_schema(conn: sqlite3.Connection) -> None:
    existing = {r[1] for r in conn.execute("PRAGMA table_info(corrections)").fetchall()}
    for col_name, col_def in _MIGRATION_COLUMNS:
        if col_name not in existing:
            conn.execute(f"ALTER TABLE corrections ADD COLUMN {col_name} {col_def}")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_corr_phash ON corrections(gorsel_phash)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_corr_fon ON corrections(fon_kodu)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_corr_onay ON corrections(uzman_onayi)")
    conn.commit()


def _connect(db_path: Optional[Path] = None, readonly: bool = False) -> Optional[sqlite3.Connection]:
    path = Path(db_path).expanduser().resolve() if db_path else default_feedback_db_path()
    if readonly:
        if not path.is_file():
            return None
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        return conn
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS corrections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            yanlis_okuma TEXT DEFAULT '',
            dogru_latin TEXT NOT NULL,
            dogru_arapca TEXT DEFAULT '',
            rasm_iskelet TEXT DEFAULT '',
            hat_turu TEXT DEFAULT 'genel',
            prev_latin TEXT DEFAULT '',
            next_latin TEXT DEFAULT '',
            notlar TEXT DEFAULT '',
            frekans INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(dogru_latin, rasm_iskelet, hat_turu, prev_latin, next_latin)
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_corr_rasm ON corrections(rasm_iskelet)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_corr_latin ON corrections(dogru_latin)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_corr_yanlis ON corrections(yanlis_okuma)")
    conn.commit()
    _migrate_schema(conn)
    return conn


def _norm_key(val: Optional[str]) -> str:
    return (val or "").strip().lower()


def _compute_dhash_from_pil(im, hash_size: int = 8) -> str:
    from PIL import Image

    gray = im.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(gray.getdata())
    bits = 0
    for row in range(hash_size):
        row_start = row * (hash_size + 1)
        for col in range(hash_size):
            bits = (bits << 1) | (1 if pixels[row_start + col] > pixels[row_start + col + 1] else 0)
    return f"{bits:0{(hash_size * hash_size) // 4}x}"


def compute_dhash(image_path: Path, hash_size: int = 8) -> str:
    from PIL import Image

    with Image.open(image_path) as im:
        return _compute_dhash_from_pil(im, hash_size=hash_size)


def hamming_distance_hex(h1: str, h2: str) -> int:
    if not h1 or not h2 or len(h1) != len(h2):
        return 999
    return bin(int(h1, 16) ^ int(h2, 16)).count("1")


def _save_word_crop(
    src_path: Path,
    crops_dir: Path,
    bbox_yuzde: Optional[Sequence[float]] = None,
) -> tuple[str, str, str]:
    """
    Görseli (varsa yüzdelik bbox ile kırparak) kayıpsız PNG olarak `crops_dir` içine kaydeder.
    Döner: (saved_path_str, phash_hex, bbox_json_str)
    """
    from PIL import Image

    bbox_json = ""
    with Image.open(src_path) as im:
        im = im.convert("RGB")
        if bbox_yuzde and len(bbox_yuzde) == 4:
            x1, y1, x2, y2 = [float(v) for v in bbox_yuzde]
            x1, x2 = max(0.0, min(x1, x2)), min(100.0, max(x1, x2))
            y1, y2 = max(0.0, min(y1, y2)), min(100.0, max(y1, y2))
            if x2 > x1 and y2 > y1:
                w, h = im.size
                px = (int(round(x1 * w / 100.0)), int(round(y1 * h / 100.0)), int(round(x2 * w / 100.0)), int(round(y2 * h / 100.0)))
                im = im.crop(px)
                bbox_json = json.dumps([round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)])
        phash = _compute_dhash_from_pil(im)
        crops_dir.mkdir(parents=True, exist_ok=True)
        digest_src = f"{src_path.name}|{bbox_json}|{im.size}|{phash}".encode("utf-8")
        digest = hashlib.sha256(digest_src).hexdigest()[:16]
        out_path = (crops_dir / f"{digest}.png").resolve()
        if not out_path.is_file():
            im.save(out_path, format="PNG", optimize=True)
    return str(out_path), phash, bbox_json


def record_correction(
    dogru_latin: str,
    yanlis_okuma: str = "",
    dogru_arapca: str = "",
    rasm_iskelet: str = "",
    hat_turu: str = "genel",
    prev_latin: str = "",
    next_latin: str = "",
    notlar: str = "",
    db_path: Optional[Path] = None,
    gorsel_yolu: str = "",
    bbox_yuzde: Optional[Sequence[float]] = None,
    belge_id: str = "",
    belge_turu: str = "",
    fon_kodu: str = "",
    tarih_donem: str = "",
    uzman_onayi: bool = False,
    uzman_kimligi: str = "",
    kaynak_lisans: str = "private_local",
) -> Dict[str, Any]:
    import datetime as _dt

    d_lat = (dogru_latin or "").strip()
    if not d_lat:
        raise ValueError("dogru_latin parametresi boş olamaz.")
    u_kimlik = (uzman_kimligi or "").strip()
    if uzman_onayi and not u_kimlik:
        raise ValueError("uzman_onayi=True için uzman_kimligi zorunludur (kendi tahminini öğrenme koruması).")
    onay_tarihi = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds") if uzman_onayi else ""

    hat = _norm_key(hat_turu) or "genel"
    p_lat = _norm_key(prev_latin)
    n_lat = _norm_key(next_latin)
    y_ok = (yanlis_okuma or "").strip()
    d_ar = (dogru_arapca or "").strip()
    rasm = (rasm_iskelet or "").strip()

    if not rasm and d_ar:
        try:
            from rasm_ara import to_rasm
            rasm = to_rasm(d_ar)
        except Exception:
            rasm = ""

    target_path = Path(db_path).expanduser().resolve() if db_path else default_feedback_db_path()
    saved_crop = ""
    phash = ""
    bbox_json = ""
    if gorsel_yolu and str(gorsel_yolu).strip():
        src_p = Path(str(gorsel_yolu)).expanduser().resolve()
        if src_p.is_file():
            saved_crop, phash, bbox_json = _save_word_crop(src_p, target_path.parent / "crops", bbox_yuzde=bbox_yuzde)

    onay_int = 1 if uzman_onayi else 0
    conn = _connect(target_path, readonly=False)
    assert conn is not None
    try:
        conn.execute(
            """
            INSERT INTO corrections (
                yanlis_okuma, dogru_latin, dogru_arapca, rasm_iskelet,
                hat_turu, prev_latin, next_latin, notlar, frekans,
                kelime_gorsel_yolu, gorsel_phash, belge_id, belge_turu,
                fon_kodu, tarih_donem, bbox_json, uzman_onayi, uzman_kimligi, onay_tarihi, kaynak_lisans
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(dogru_latin, rasm_iskelet, hat_turu, prev_latin, next_latin)
            DO UPDATE SET
                frekans = frekans + 1,
                yanlis_okuma = CASE WHEN excluded.yanlis_okuma != '' THEN excluded.yanlis_okuma ELSE corrections.yanlis_okuma END,
                dogru_arapca = CASE WHEN excluded.dogru_arapca != '' THEN excluded.dogru_arapca ELSE corrections.dogru_arapca END,
                notlar = CASE WHEN excluded.notlar != '' THEN excluded.notlar ELSE corrections.notlar END,
                kelime_gorsel_yolu = CASE WHEN excluded.kelime_gorsel_yolu != '' THEN excluded.kelime_gorsel_yolu ELSE corrections.kelime_gorsel_yolu END,
                gorsel_phash = CASE WHEN excluded.gorsel_phash != '' THEN excluded.gorsel_phash ELSE corrections.gorsel_phash END,
                belge_id = CASE WHEN excluded.belge_id != '' THEN excluded.belge_id ELSE corrections.belge_id END,
                belge_turu = CASE WHEN excluded.belge_turu != '' THEN excluded.belge_turu ELSE corrections.belge_turu END,
                fon_kodu = CASE WHEN excluded.fon_kodu != '' THEN excluded.fon_kodu ELSE corrections.fon_kodu END,
                tarih_donem = CASE WHEN excluded.tarih_donem != '' THEN excluded.tarih_donem ELSE corrections.tarih_donem END,
                bbox_json = CASE WHEN excluded.bbox_json != '' THEN excluded.bbox_json ELSE corrections.bbox_json END,
                uzman_onayi = MAX(COALESCE(corrections.uzman_onayi, 0), excluded.uzman_onayi),
                uzman_kimligi = CASE WHEN excluded.uzman_kimligi != '' THEN excluded.uzman_kimligi ELSE corrections.uzman_kimligi END,
                onay_tarihi = CASE WHEN excluded.onay_tarihi != '' THEN excluded.onay_tarihi ELSE corrections.onay_tarihi END,
                kaynak_lisans = CASE WHEN excluded.kaynak_lisans != '' THEN excluded.kaynak_lisans ELSE corrections.kaynak_lisans END,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                y_ok,
                d_lat,
                d_ar,
                rasm,
                hat,
                p_lat,
                n_lat,
                (notlar or "").strip(),
                saved_crop,
                phash,
                (belge_id or "").strip(),
                (belge_turu or "").strip(),
                (fon_kodu or "").strip(),
                (tarih_donem or "").strip(),
                bbox_json,
                onay_int,
                u_kimlik,
                onay_tarihi,
                (kaynak_lisans or "private_local").strip(),
            ),
        )
        conn.commit()
        row = conn.execute(
            """
            SELECT * FROM corrections
            WHERE dogru_latin=? AND rasm_iskelet=? AND hat_turu=? AND prev_latin=? AND next_latin=?
            """,
            (d_lat, rasm, hat, p_lat, n_lat),
        ).fetchone()
        return {
            "durum": "kaydedildi",
            "db_yolu": str(target_path),
            "gorsel_kaydedildi": bool(saved_crop),
            "kayit": dict(row) if row else {},
        }
    finally:
        conn.close()


def lookup_feedback_boosts(
    rasm_iskelet: str = "",
    hat_turu: str = "genel",
    prev_latin: str = "",
    next_latin: str = "",
    db_path: Optional[Path] = None,
) -> Dict[str, float]:
    """
    Yalnızca uzman onaylı (`uzman_onayi=1`) düzeltmeler için `{norm_dogru_latin: boost_puani}`
    sözlüğü döndürür. Kendi tahminini öğrenme engellenir.
    """
    conn = _connect(db_path, readonly=True)
    if conn is None:
        return {}
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(corrections)").fetchall()}
        onay_filter = "AND COALESCE(uzman_onayi, 1) = 1" if "uzman_onayi" in cols else ""
        hat = _norm_key(hat_turu) or "genel"
        p_lat = _norm_key(prev_latin)
        n_lat = _norm_key(next_latin)
        rasm = (rasm_iskelet or "").strip()

        if rasm:
            rows = conn.execute(
                f"""
                SELECT dogru_latin, hat_turu, prev_latin, next_latin, frekans
                FROM corrections
                WHERE (rasm_iskelet = ? OR rasm_iskelet = '') {onay_filter}
                ORDER BY frekans DESC
                LIMIT 100
                """,
                (rasm,),
            ).fetchall()
        else:
            where = "WHERE COALESCE(uzman_onayi, 1) = 1" if "uzman_onayi" in cols else ""
            rows = conn.execute(
                f"""
                SELECT dogru_latin, hat_turu, prev_latin, next_latin, frekans
                FROM corrections
                {where}
                ORDER BY frekans DESC
                LIMIT 100
                """
            ).fetchall()

        boosts: Dict[str, float] = {}
        for r in rows:
            key = _norm_key(r["dogru_latin"])
            if not key:
                continue
            freq = max(1, int(r["frekans"] or 1))
            score = min(14.0, 5.0 + 1.5 * (freq - 1))
            if _norm_key(r["hat_turu"]) == hat:
                score += 2.0
            if p_lat and _norm_key(r["prev_latin"]) == p_lat:
                score += 3.0
            if n_lat and _norm_key(r["next_latin"]) == n_lat:
                score += 3.0
            if score > boosts.get(key, 0.0):
                boosts[key] = round(score, 2)
        return boosts
    except Exception:
        return {}
    finally:
        conn.close()


def search_visual_examples(
    sorgu_latin: str = "",
    sorgu_arapca: str = "",
    rasm_iskelet: str = "",
    hat_turu: str = "",
    fon_kodu: str = "",
    gorsel_yolu: str = "",
    sadece_onayli: bool = True,
    limit: int = 6,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Görsel paleografya bankasında kelime, rasm, hat türü, fon kodu ve isteğe bağlı
    dHash görsel benzerliğiyle gerçek el yazısı örnekleri arar.
    """
    conn = _connect(db_path, readonly=True)
    if conn is None:
        return {"toplam": 0, "sonuclar": []}

    query_phash = ""
    if gorsel_yolu and str(gorsel_yolu).strip():
        gp = Path(str(gorsel_yolu)).expanduser().resolve()
        if gp.is_file():
            try:
                query_phash = compute_dhash(gp)
            except Exception:
                query_phash = ""

    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(corrections)").fetchall()}
        where = "WHERE COALESCE(uzman_onayi, 1) = 1" if (sadece_onayli and "uzman_onayi" in cols) else ""
        rows = conn.execute(f"SELECT * FROM corrections {where} ORDER BY updated_at DESC, id DESC LIMIT 500").fetchall()

        qlat = _norm_key(sorgu_latin)
        qar = (sorgu_arapca or "").strip()
        qrasm = (rasm_iskelet or "").strip()
        qhat = _norm_key(hat_turu)
        qfon = _norm_key(fon_kodu)

        scored: List[Dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            score = 0.0
            dlat = _norm_key(d.get("dogru_latin"))
            dar = str(d.get("dogru_arapca") or "").strip()
            drasm = str(d.get("rasm_iskelet") or "").strip()
            dhat = _norm_key(d.get("hat_turu"))
            dfon = _norm_key(d.get("fon_kodu"))
            dimg = str(d.get("kelime_gorsel_yolu") or "").strip()
            dph = str(d.get("gorsel_phash") or "").strip()

            if qlat:
                if dlat == qlat:
                    score += 100.0
                elif qlat in dlat:
                    score += 50.0
            if qar:
                if dar == qar:
                    score += 100.0
                elif qar in dar:
                    score += 50.0
            if qrasm and drasm:
                if drasm == qrasm:
                    score += 80.0
                elif qrasm in drasm or drasm in qrasm:
                    score += 35.0
            if qhat and qhat != "genel" and dhat == qhat:
                score += 20.0
            if qfon and dfon == qfon:
                score += 15.0

            hamming = None
            if query_phash and dph:
                hamming = hamming_distance_hex(query_phash, dph)
                if hamming <= 16:
                    score += max(0.0, 60.0 - hamming * 3.0)

            has_crop = bool(dimg and Path(dimg).is_file())
            if has_crop:
                score += 5.0

            if (qlat or qar or qrasm or query_phash) and score <= 5.0 and not (qhat and dhat == qhat):
                continue

            d["skor"] = round(score, 2)
            d["gorsel_var"] = has_crop
            if hamming is not None and hamming < 999:
                d["gorsel_benzerlik_hamming"] = hamming
            scored.append(d)

        scored.sort(key=lambda x: (-x["skor"], -int(x.get("frekans") or 1)))
        top = scored[: max(1, int(limit))]
        return {"toplam": len(scored), "sorgu_phash": query_phash or None, "sonuclar": top}
    finally:
        conn.close()


def export_htr_dataset(out_jsonl: Path, db_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    Yalnızca uzman onaylı (`uzman_onayi=1`) ve gerçek görsel kesitine sahip kayıtları
    standart JSONL eğitim kümesi olarak dışa aktarır.
    """
    conn = _connect(db_path, readonly=True)
    if conn is None:
        return {"exported": 0, "output_jsonl": str(out_jsonl)}
    try:
        rows = conn.execute(
            """
            SELECT * FROM corrections
            WHERE COALESCE(uzman_onayi, 1) = 1 AND kelime_gorsel_yolu != ''
            ORDER BY id ASC
            """
        ).fetchall()
        out_records: List[Dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            img_p = Path(str(d.get("kelime_gorsel_yolu") or ""))
            if not img_p.is_file():
                continue
            out_records.append(
                {
                    "id": f"FB_{d['id']}",
                    "archive_ref": d.get("belge_id") or "",
                    "fon_kodu": d.get("fon_kodu") or "",
                    "script": d.get("hat_turu") or "genel",
                    "image_path": str(img_p),
                    "image_phash": d.get("gorsel_phash") or "",
                    "reference_latin": d.get("dogru_latin") or "",
                    "reference_arabic": d.get("dogru_arapca") or "",
                    "verified_by_expert": True,
                    "source_license": d.get("kaynak_lisans") or "private_local",
                }
            )
        out_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with out_jsonl.open("w", encoding="utf-8") as f:
            for rec in out_records:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return {"exported": len(out_records), "output_jsonl": str(out_jsonl)}
    finally:
        conn.close()


def delete_correction(
    correction_id: int,
    delete_crop_file: bool = True,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    conn = _connect(db_path, readonly=False)
    assert conn is not None
    try:
        row = conn.execute("SELECT kelime_gorsel_yolu FROM corrections WHERE id = ?", (int(correction_id),)).fetchone()
        if row is None:
            return {"silindi": False, "id": int(correction_id)}
        crop_deleted = False
        crop_p = str(row["kelime_gorsel_yolu"] or "").strip()
        if delete_crop_file and crop_p:
            fp = Path(crop_p)
            if fp.is_file():
                fp.unlink()
                crop_deleted = True
        conn.execute("DELETE FROM corrections WHERE id = ?", (int(correction_id),))
        conn.commit()
        return {"silindi": True, "id": int(correction_id), "gorsel_silindi": crop_deleted}
    finally:
        conn.close()


def purge_unapproved(db_path: Optional[Path] = None) -> Dict[str, Any]:
    conn = _connect(db_path, readonly=False)
    assert conn is not None
    try:
        rows = conn.execute("SELECT id, kelime_gorsel_yolu FROM corrections WHERE COALESCE(uzman_onayi, 0) = 0").fetchall()
        deleted_crops = 0
        for r in rows:
            cp = str(r["kelime_gorsel_yolu"] or "").strip()
            if cp and Path(cp).is_file():
                Path(cp).unlink()
                deleted_crops += 1
        conn.execute("DELETE FROM corrections WHERE COALESCE(uzman_onayi, 0) = 0")
        conn.commit()
        return {"silinen_kayit": len(rows), "silinen_gorsel": deleted_crops}
    finally:
        conn.close()


def list_corrections(limit: int = 50, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    conn = _connect(db_path, readonly=True)
    if conn is None:
        return []
    try:
        rows = conn.execute(
            "SELECT * FROM corrections ORDER BY updated_at DESC, id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
