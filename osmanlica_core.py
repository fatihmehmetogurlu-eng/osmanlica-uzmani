#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlıca Uzmanı — Ortak Çekirdek Profil Yöneticisi, Salt-Okunur DB Adaptörü ve
Çevrimiçi Sözlük Bağlantı Yardımcısı (osmanlica_core.py)

Desteklenen 4 profil:
- private_local   : MacBook / Raspberry Pi tam özel bilgi bankası (osmanlica_kb.db)
- private_server  : Oracle VPS sunucu profili (data/osmanlica_kb.db)
- public_local    : GitHub açık sürüm yerel profili (YALNIZCA doğrulanmış public DB)
- public_cloud_mcp: GitHub + yetkili uzak MCP profili (yerel özel DB erişimi YOK)

Güvenlik Kuralları (v2.4.2.1):
- Bilinmeyen profil kesinlikle ValueError ile reddedilir.
- Public ortamda (OSMANLICA_PUBLIC_ONLY=1 veya public paket dizininde) private profile
  veya özel DB'ye geçiş PermissionError ile engellenir.
- Public profilde YALNIZCA dosya adına veya 3 tabloya güvenilmez:
  1) `ingest_log` içinde `osmanlica_public_kb_v%` public release damgası ZORUNLUDUR.
  2) Özel/telifli tablolar (`kitap_sayfalari`, `youtube_dersleri`, `dogrulanmis_okumalar`,
     `kamus_harf_indeksi`, `sozluk_tanikliklari`) varsa KESİNLİKLE 0 satır olmalıdır.
  3) `sozluk`, `yer_adlari`, `osmanlica_ibareler` tablolarındaki `kaynak` değerleri
     yalnızca doğrulanmış açık lisanslı kaynak etiketleri (allowlist) olabilir.
  4) İsteğe bağlı veya kurulum manifesti mevcutsa SHA-256 eşleşmesi de doğrulanabilir.
- Tüm bilgi bankası sorguları salt-okunur (`?mode=ro`) bağlantı açar; eksik DB'de
  asla boş SQLite dosyası oluşturmaz.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Dict, Optional, Set
from urllib.parse import quote

VALID_PROFILES = (
    "private_local",
    "private_server",
    "public_local",
    "public_cloud_mcp",
)

PUBLIC_PROFILES = ("public_local", "public_cloud_mcp")
PRIVATE_PROFILES = ("private_local", "private_server")

_PRIVATE_DB_NAMES = {"osmanlica_kb.db", "osmanlica_arsiv.db"}
_MUST_BE_EMPTY_TABLES = (
    "kitap_sayfalari",
    "youtube_dersleri",
    "dogrulanmis_okumalar",
    "kamus_harf_indeksi",
    "sozluk_tanikliklari",
)

# Public DB'de kaynak sütununda izin verilen doğrulanmış açık etiketler (tam eşleşme)
ALLOWED_PUBLIC_SOURCE_LABELS: Set[str] = {
    "Wiktionary Ottoman Turkish (Kaikki, CC BY-SA 4.0)",
    "UD_Ottoman_Turkish-BOUN (CC BY-SA 4.0)",
    "UD_Ottoman_Turkish-DUDU (CC BY-SA 4.0)",
    "BUCOLIN RuznamceNER (Apache-2.0)",
    "OpenITI MAKHZAN (CC BY 4.0)",
    "Wikidata Historical Ottoman Units (CC0 1.0)",
    "TurkOpenData (Apache-2.0)",
    "ottoDict / joom/dilacar (MIT)",
    "Ottoman Gazetteer (whanley/Ottoman-Gazetteer, CC BY-NC 4.0)",
    "OttomanNLP Place Names Gazetteer (CC BY-NC 4.0)",
    "BUCOLIN HisTR (CC BY-NC 4.0)",
    "Open Historical Corpora (Attested Latin Form)",
    "Open Historical Corpora (Attested Ottoman Form)",
    "Open Historical Corpora (Low-Support Rare Form)",
    "Open Historical Corpora (Attested Bigram)",
    "Osmanlıca Uzmanı Referans Tablosu",
}

MANAGED_MARKER_FILENAME = ".osmanlica_public_managed.json"
RELEASE_MANIFEST_FILENAME = "db_release_manifest.json"
_VERIFIED_DB_SHA_CACHE: Dict[tuple, str] = {}


def get_version(base_dir: Optional[Path] = None) -> str:
    root = (base_dir or Path(__file__).resolve().parent).resolve()
    for cand in (root, root.parent, root.parent.parent, root.parent.parent.parent):
        vp = cand / "VERSION"
        if vp.is_file():
            return vp.read_text(encoding="utf-8").strip()
    return "unknown"


def lugatim_url(word: str) -> str:
    """Ücretsiz resmî Kubbealtı Lugatı (lugatim.com) için doğru URL kodlamalı referans bağlantısı."""
    cleaned = (word or "").strip()
    if not cleaned:
        return "https://lugatim.com/"
    return f"https://lugatim.com/s/{quote(cleaned, safe='')}"


def sha256_file(path: Path) -> str:
    p = path.resolve()
    st = p.stat()
    cache_key = (str(p), st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
    cached = _VERIFIED_DB_SHA_CACHE.get(cache_key)
    if cached is not None:
        return cached
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    digest = h.hexdigest()
    _VERIFIED_DB_SHA_CACHE[cache_key] = digest
    return digest


def resolve_expected_public_db_sha256(
    base_dir: Optional[Path] = None,
    db_path: Optional[Path] = None,  # Kasıtlı olarak kullanılmaz: harici DB dizinindeki manifest güvenilir değildir!
) -> Optional[str]:
    """
    Doğrulanmış Release manifestindeki (db_release_manifest.json) veya yönetilen
    kurulum işaretçisindeki (.osmanlica_public_managed.json) beklenen public DB
    SHA-256 değerini YALNIZCA güvenilir kurulum/paket kökünden çözer.
    Veritabanının bulunduğu rastgele harici dizindeki bir manifest ASLA güvenilir
    referans kabul edilmez!
    """
    _ = db_path  # Harici DB dizini kasıtlı olarak yoksayılır (güvenlik kuralı)
    search_dirs = []
    if base_dir is not None:
        cur = base_dir.resolve()
        for _ in range(5):
            search_dirs.append(cur)
            if cur.parent == cur:
                break
            cur = cur.parent
    core_dir = Path(__file__).resolve().parent.resolve()
    search_dirs.append(core_dir)
    osm_home = os.environ.get("OSMANLICA_HOME", "").strip()
    if osm_home:
        search_dirs.append(Path(osm_home).expanduser().resolve())

    seen = set()
    for d in search_dirs:
        if d in seen:
            continue
        seen.add(d)
        rel_man = d / RELEASE_MANIFEST_FILENAME
        if rel_man.is_file() and not rel_man.is_symlink():
            try:
                data = json.loads(rel_man.read_text(encoding="utf-8"))
                sha = str(data.get("db_sha256") or "").strip().lower()
                if len(sha) == 64 and all(c in "0123456789abcdef" for c in sha):
                    return sha
            except Exception:
                # Bozuk manifest sessizce atlanıp başka yere düşmesin; fail-closed için None döner
                return None
        marker = d / MANAGED_MARKER_FILENAME
        if marker.is_file() and not marker.is_symlink():
            try:
                data = json.loads(marker.read_text(encoding="utf-8"))
                if data.get("managed_by") == "osmanlica-uzmani-public-installer":
                    sha = str(data.get("db_sha256") or "").strip().lower()
                    if len(sha) == 64 and all(c in "0123456789abcdef" for c in sha):
                        return sha
            except Exception:
                return None
    return None


def _find_managed_marker(start_dir: Path) -> Optional[Dict[str, object]]:
    """Kurulu skill dizininden veya üst dizinlerden .osmanlica_public_managed.json işaretçisini okur."""
    cur = start_dir.resolve()
    for _ in range(5):
        marker = cur / MANAGED_MARKER_FILENAME
        if marker.is_file():
            try:
                data = json.loads(marker.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("managed_by") == "osmanlica-uzmani-public-installer":
                    return data
            except Exception:
                pass
        if cur.parent == cur:
            break
        cur = cur.parent
    return None


def is_public_only_runtime(base_dir: Optional[Path] = None) -> bool:
    if os.environ.get("OSMANLICA_PUBLIC_ONLY", "").strip().lower() in ("1", "true", "yes"):
        return True
    root = (base_dir or Path(__file__).resolve().parent).resolve()
    if _find_managed_marker(root) is not None:
        return True
    if (root / "data" / "osmanlica_public_kb.db").is_file() and not (root / "osmanlica_kb.db").is_file():
        return True
    return False


def resolve_profile(
    profile: Optional[str] = None,
    base_dir: Optional[Path] = None,
) -> str:
    public_locked = is_public_only_runtime(base_dir)
    env_profile = os.environ.get("OSMANLICA_PROFILE", "").strip()
    chosen = (profile or env_profile or ("public_local" if public_locked else "private_local")).strip()

    if chosen not in VALID_PROFILES:
        raise ValueError(f"Bilinmeyen profil: {chosen!r}. Geçerli profiller: {VALID_PROFILES}")
    if public_locked and chosen in PRIVATE_PROFILES:
        raise PermissionError(f"Public ortamda özel profile ({chosen}) geçiş engellendi.")
    return chosen


def resolve_kb_path(
    profile: Optional[str] = None,
    base_dir: Optional[Path] = None,
    env_db_path: Optional[str] = None,
) -> Path:
    root = (base_dir or Path(__file__).resolve().parent).resolve()
    prof = resolve_profile(profile=profile, base_dir=root)
    override = env_db_path if env_db_path is not None else os.environ.get("OSMANLICA_DB_PATH", "").strip()

    if prof in PUBLIC_PROFILES:
        if override:
            cand = Path(override).expanduser().resolve()
            if cand.name in _PRIVATE_DB_NAMES:
                raise PermissionError(
                    f"Public profilde ({prof}) özel veritabanına ({cand.name}) erişim engellendi."
                )
            return cand

        # 1. OSMANLICA_HOME ortam değişkeni
        osm_home = os.environ.get("OSMANLICA_HOME", "").strip()
        if osm_home:
            c_home = (Path(osm_home).expanduser().resolve() / "data" / "osmanlica_public_kb.db")
            if c_home.is_file():
                return c_home

        # 2. Kurulu skill dizinindeki .osmanlica_public_managed.json işaretçisi
        marker = _find_managed_marker(root)
        if marker:
            m_db = marker.get("db_path")
            if isinstance(m_db, str) and m_db.strip():
                p_db = Path(m_db).expanduser().resolve()
                if p_db.name in _PRIVATE_DB_NAMES:
                    raise PermissionError("Public işaretçi özel veritabanını gösteremez.")
                return p_db

        # 3. base_dir ve üst dizinlerde data/osmanlica_public_kb.db
        cur = root
        for _ in range(5):
            cand = (cur / "data" / "osmanlica_public_kb.db").resolve()
            if cand.is_file():
                return cand
            if cur.parent == cur:
                break
            cur = cur.parent

        # 4. Varsayılan kullanıcı kurulum konumu (~/.osmanlica-uzmani/data/osmanlica_public_kb.db)
        user_default = (Path.home() / ".osmanlica-uzmani" / "data" / "osmanlica_public_kb.db").resolve()
        if user_default.is_file():
            return user_default

        return (root / "data" / "osmanlica_public_kb.db").resolve()

    if override:
        return Path(override).expanduser().resolve()
    if prof == "private_server":
        return (root / "data" / "osmanlica_kb.db").resolve()
    return (root / "osmanlica_kb.db").resolve()


def verify_db_allowed_for_profile(
    conn: sqlite3.Connection,
    profile: str,
    db_path: Optional[Path] = None,
    expected_sha256: Optional[str] = None,
    base_dir: Optional[Path] = None,
) -> None:
    """
    Public profilde açılan SQLite dosyasının gerçekten doğrulanmış bir public KB olduğunu denetler:
    - Yalnızca dosya adına veya 3 tabloya güvenmez.
    - Boş olması gereken özel/telifli tabloların 0 satır olduğunu doğrular.
    - `ingest_log` içinde `osmanlica_public_kb_v%` public release damgasını zorunlu kılar.
    - `sozluk`, `yer_adlari`, `osmanlica_ibareler` içindeki `kaynak` değerlerinin yalnızca
      doğrulanmış açık lisanslı kaynak etiketleri (allowlist) olmasını zorunlu kılar.
    - Release manifestinden veya çağrıdan gelen beklenen SHA-256 değerini (ortam değişkeniyle
      farklı DB verilse dahi!) zorunlu doğrular.
    """
    if profile not in PUBLIC_PROFILES:
        return

    tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}

    # 1. Özel / telifli tablolar kesinlikle 0 satır olmalı
    for priv_tbl in _MUST_BE_EMPTY_TABLES:
        if priv_tbl in tbls:
            n = conn.execute(f'SELECT COUNT(*) FROM "{priv_tbl}"').fetchone()[0]
            if n > 0:
                raise PermissionError(
                    f"Public profilde ({profile}) özel içerikli veritabanı ({priv_tbl}={n}) reddedildi."
                )

    # 2. Public release damgası zorunlu (ingest_log)
    if "ingest_log" not in tbls:
        raise PermissionError(
            f"Public profilde ({profile}) doğrulanmamış veritabanı reddedildi: ingest_log public damgası yok."
        )
    log_codes = [
        str(r[0] or "")
        for r in conn.execute("SELECT kaynak_kodu FROM ingest_log").fetchall()
    ]
    if not log_codes or not all(c.startswith("osmanlica_public_kb_v") for c in log_codes):
        raise PermissionError(
            f"Public profilde ({profile}) doğrulanmamış veritabanı reddedildi: geçersiz ingest_log damgası ({log_codes[:3]})."
        )

    # 3. Kaynak etiketleri yalnızca doğrulanmış açık kaynak allowlist'inden olabilir
    for src_tbl in ("sozluk", "yer_adlari", "osmanlica_ibareler"):
        if src_tbl not in tbls:
            continue
        cols = {r[1] for r in conn.execute(f'PRAGMA table_info("{src_tbl}")').fetchall()}
        if "kaynak" not in cols:
            continue
        distinct_sources = [
            str(r[0] or "").strip()
            for r in conn.execute(f'SELECT DISTINCT kaynak FROM "{src_tbl}"').fetchall()
        ]
        for s in distinct_sources:
            if s not in ALLOWED_PUBLIC_SOURCE_LABELS:
                raise PermissionError(
                    f"Public profilde ({profile}) doğrulanmamış veri kaynağı reddedildi ({src_tbl}.kaynak={s!r})."
                )

    # 4. Çalışma zamanı SHA-256 fail-closed doğrulaması:
    # Geçerli beklenen SHA-256 bulunamazsa (eksik/boş/bozuk manifest) ASLA atlanmaz -> PermissionError!
    effective_sha = (expected_sha256 or "").strip().lower() or resolve_expected_public_db_sha256(base_dir=base_dir)
    if not effective_sha or len(effective_sha) != 64 or not all(c in "0123456789abcdef" for c in effective_sha):
        raise PermissionError(
            f"Public profilde ({profile}) doğrulanmış veritabanı SHA-256 referansı (db_release_manifest.json) "
            f"bulunamadı veya geçersiz — güvenlik gereği bağlantı reddedildi (fail-closed)."
        )
    if db_path is None:
        raise PermissionError("Public veritabanı doğrulaması için dosya yolu zorunludur.")
    actual = sha256_file(db_path)
    if actual.lower() != effective_sha:
        raise PermissionError(
            f"Public veritabanı SHA-256 uyuşmazlığı (sahte/değiştirilmiş DB reddedildi): "
            f"beklenen={effective_sha[:12]}..., gerçek={actual[:12]}..."
        )


def open_kb_readonly(
    profile: Optional[str] = None,
    base_dir: Optional[Path] = None,
    env_db_path: Optional[str] = None,
    expected_sha256: Optional[str] = None,
) -> sqlite3.Connection:
    prof = resolve_profile(profile=profile, base_dir=base_dir)
    db_path = resolve_kb_path(profile=prof, base_dir=base_dir, env_db_path=env_db_path)
    if not db_path.is_file():
        raise FileNotFoundError(
            f"Açık bilgi bankası bulunamadı: {db_path.name}. "
            f"Lütfen `python3 kurulum.py` ile kurulumu tamamlayın veya OSMANLICA_DB_PATH ayarlayın."
        )
    conn = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        verify_db_allowed_for_profile(
            conn,
            prof,
            db_path=db_path,
            expected_sha256=expected_sha256,
            base_dir=base_dir,
        )
    except Exception:
        conn.close()
        raise
    return conn


def get_runtime_info(profile: Optional[str] = None, base_dir: Optional[Path] = None) -> Dict[str, object]:
    root = (base_dir or Path(__file__).resolve().parent).resolve()
    prof = resolve_profile(profile=profile, base_dir=root)
    db_path = resolve_kb_path(profile=prof, base_dir=root)
    return {
        "version": get_version(root),
        "profile": prof,
        "public_only": prof in PUBLIC_PROFILES,
        "db_filename": db_path.name,
        "db_exists": db_path.is_file(),
    }
