#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Aktif Öğrenme ve Doğrulanmış Düzeltme Belleği (feedback_memory.py)

`osmanlica_kb.db` daima salt-okunur kalır. Kullanıcı veya uzman tarafından onaylanan
okuma düzeltmeleri ayrı, yazılabilir bir SQLite dosyasında tutulur:
  - `OSMANLICA_FEEDBACK_DB` ortam değişkeni (varsa)
  - Varsayılan: `~/.osmanlica_uzmani/feedback.db`

Her düzeltme kaydı (`yanlis_okuma`, `dogru_latin`, `dogru_arapca`, `rasm_iskelet`,
`hat_turu`, `prev_latin`, `next_latin`, `notlar`, `frekans`) saklanır ve `rasm_ara`
ile `solve_line_rasm` içinde kalibre edilmiş bir öncelik artışı (+boost) sağlar.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional


def default_feedback_db_path() -> Path:
    env_p = os.environ.get("OSMANLICA_FEEDBACK_DB", "").strip()
    if env_p:
        return Path(env_p).expanduser().resolve()
    return (Path.home() / ".osmanlica_uzmani" / "feedback.db").resolve()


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
    return conn


def _norm_key(val: Optional[str]) -> str:
    return (val or "").strip().lower()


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
) -> Dict[str, Any]:
    d_lat = (dogru_latin or "").strip()
    if not d_lat:
        raise ValueError("dogru_latin parametresi boş olamaz.")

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
    conn = _connect(target_path, readonly=False)
    assert conn is not None
    try:
        conn.execute(
            """
            INSERT INTO corrections (
                yanlis_okuma, dogru_latin, dogru_arapca, rasm_iskelet,
                hat_turu, prev_latin, next_latin, notlar, frekans
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
            ON CONFLICT(dogru_latin, rasm_iskelet, hat_turu, prev_latin, next_latin)
            DO UPDATE SET
                frekans = frekans + 1,
                yanlis_okuma = CASE WHEN excluded.yanlis_okuma != '' THEN excluded.yanlis_okuma ELSE corrections.yanlis_okuma END,
                dogru_arapca = CASE WHEN excluded.dogru_arapca != '' THEN excluded.dogru_arapca ELSE corrections.dogru_arapca END,
                notlar = CASE WHEN excluded.notlar != '' THEN excluded.notlar ELSE corrections.notlar END,
                updated_at = CURRENT_TIMESTAMP
            """,
            (y_ok, d_lat, d_ar, rasm, hat, p_lat, n_lat, (notlar or "").strip()),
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
    Verilen rasm iskeleti/hat/bağlam için `{norm_dogru_latin: boost_puani}` sözlüğü döndürür.
    Kayıt yoksa veya DB henüz oluşturulmadıysa boş sözlük döndürür.
    """
    conn = _connect(db_path, readonly=True)
    if conn is None:
        return {}
    try:
        hat = _norm_key(hat_turu) or "genel"
        p_lat = _norm_key(prev_latin)
        n_lat = _norm_key(next_latin)
        rasm = (rasm_iskelet or "").strip()

        if rasm:
            rows = conn.execute(
                """
                SELECT dogru_latin, hat_turu, prev_latin, next_latin, frekans
                FROM corrections
                WHERE rasm_iskelet = ? OR rasm_iskelet = ''
                ORDER BY frekans DESC
                LIMIT 100
                """,
                (rasm,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT dogru_latin, hat_turu, prev_latin, next_latin, frekans
                FROM corrections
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
