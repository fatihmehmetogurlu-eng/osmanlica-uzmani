#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlıca Uzmanı v3.2.5 — Tek Komutla Çok Platformlu Kurulum, Güncelleme ve
Kaldırma Aracı (kurulum.py)

Desteklenen ortamlar: macOS (ARM64/x86_64), Linux (x86_64/ARM64), Raspberry Pi OS, Windows.
Desteklenen istemciler: Antigravity (--client antigravity), Codex (--client codex),
ChatGPT masaüstü (--client chatgpt; Codex ile ortak yapılandırma),
Claude Code (--client claude), Gemini CLI (--client gemini) veya hepsi (--client all).

Güvenlik ve Bütünlük Garantileri:
- Sistem Python'ına dokunmadan izole .venv oluşturur ve görüntü/PDF bağımlılıklarını
  (Pillow, NumPy, OpenCV, PyMuPDF) yalnızca .venv içine kurar (sudo gerektirmez).
- Kaynak kodu manifestini (manifest_public.sha256), sıkıştırılmış DB (.db.gz) SHA-256'sını,
  açılan SQLite DB SHA-256'sını, PRAGMA quick_check'i ve public DB politikasını zorunlu doğrular.
- Mevcut özel/manuel Osmanlıca Uzmanı kurulumlarının veya diğer MCP sunucularının üzerine
  sessizce yazmaz; kurulum ve kaldırma yalnızca sahiplik işaretli (.osmanlica_public_managed.json)
  dosyaları yönetir.
- Herhangi bir adımda (yarım/bozuk indirme dahil) otomatik rollback ile önceki duruma döner.
- Kurulum sonrası MCP + kurulu skill dizininden CLI (rasm_ara, siyakat, takvim_cevir,
  ebced_hesapla, belge_hazirla) + görüntü/PDF kütüphane smoke testini çalıştırır.
"""

from __future__ import annotations

import argparse
import atexit
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent
MCP_SERVER_NAME = "osmanlica-uzmani"
MANAGED_MARKER_FILENAME = ".osmanlica_public_managed.json"
MANAGED_BY_ID = "osmanlica-uzmani-public-installer"
GEMINI_MANAGED_ENV = "OSMANLICA_GEMINI_MANAGED_BY"
CODEX_BEGIN_MARKER = "# BEGIN OSMANLICA-UZMANI-PUBLIC-MANAGED"
CODEX_END_MARKER = "# END OSMANLICA-UZMANI-PUBLIC-MANAGED"
DEFAULT_RELEASE_URL_TEMPLATE = (
    "https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani/releases/download/v{version}/osmanlica_public_kb.db.gz"
)
_SHA256_HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_TOML_BOOTSTRAP_DIR: Optional[Path] = None
_CODEX_FORCE_REMOVE_RE = re.compile(
    r"(?ms)^\s*\[\s*(?:\"mcp_servers\"|'mcp_servers'|mcp_servers)\."
    r"(?:\"osmanlica-uzmani\"|'osmanlica-uzmani'|osmanlica-uzmani)"
    r"(?:\.[^\]]+)?\s*\][^\n]*.*?(?=^\s*\[|\Z)"
)
REQUIRED_MANIFEST_FILES = (
    "AGENTS.md",
    "LICENSE",
    "LICENSE_NOTICES.md",
    "README.en.md",
    "README.md",
    "VERSION",
    "db_release_manifest.json",
    "docs/KURULUM_CHATGPT.md",
    "docs/KURULUM_GEMINI.md",
    "docs/INSTALL_GEMINI.en.md",
    "docs/ORNEK_KULLANIM.md",
    "ornekler/README.md",
    "ornekler/Y.A.RES.00083.00078.001.jpg",
    "ornekler/Y.A.RES.00083.00078.001_cozumleme_raporu.pdf",
    "ornekler/ornek_1_arzuhal_cikti.md",
    "ornekler/ornek_2_kitabe_ebced.md",
    "ornekler/ornek_belge_test.png",
    "kurulum.py",
    "osmanlica_core.py",
    "osmanlica_mcp_server.py",
    "osmanlica_sorgula.py",
    "requirements-htr.txt",
    "requirements.txt",
    "skills/osmanlica-uzmani/SKILL.md",
    "skills/osmanlica-uzmani/references/1_Diplomatik_ve_Paleografya_El_Kitabi.md",
    "skills/osmanlica-uzmani/references/SISTEM_TALIMATI_PROMPT.md",
    "skills/osmanlica-uzmani/references/hat_atlasi.json",
    "skills/osmanlica-uzmani/references/hat_atlasi.md",
    "skills/osmanlica-uzmani/references/siyakat/algoritma.md",
    "skills/osmanlica-uzmani/references/siyakat/bitisik-yazim.md",
    "skills/osmanlica-uzmani/references/siyakat/isaret-katalogu.md",
    "skills/osmanlica-uzmani/references/siyakat/okuma-proseduru.md",
    "skills/osmanlica-uzmani/references/transkripsiyon_ve_paleografya_kilavuzu.md",
    "skills/osmanlica-uzmani/scripts/belge_hazirla.py",
    "skills/osmanlica-uzmani/scripts/ebced_hesapla.py",
    "skills/osmanlica-uzmani/scripts/eval_metrics.py",
    "skills/osmanlica-uzmani/scripts/feedback_memory.py",
    "skills/osmanlica-uzmani/scripts/htr_engine.py",
    "skills/osmanlica-uzmani/scripts/ibare_ara.py",
    "skills/osmanlica-uzmani/scripts/muhur_eslestir.py",
    "skills/osmanlica-uzmani/scripts/neural_lm.py",
    "skills/osmanlica-uzmani/scripts/olcu_sikke_fon.py",
    "skills/osmanlica-uzmani/scripts/otonom_latinize.py",
    "skills/osmanlica-uzmani/scripts/pagexml_iiif.py",
    "skills/osmanlica-uzmani/scripts/post_ocr_dogrula.py",
    "skills/osmanlica-uzmani/scripts/rasm_ara.py",
    "skills/osmanlica-uzmani/scripts/rasm_scoring_v252.py",
    "skills/osmanlica-uzmani/scripts/satir_bol.py",
    "skills/osmanlica-uzmani/scripts/siyakat.py",
    "skills/osmanlica-uzmani/scripts/takvim_cevir.py",
    "skills/osmanlica-uzmani/scripts/yer_adi_ara.py",
)
OPTIONAL_LOCAL_BUNDLE_FILES = (
    "data/osmanlica_public_kb.db",
    "data/osmanlica_public_kb.db.gz",
)


def _read_version() -> str:
    vp = REPO_ROOT / "VERSION"
    return vp.read_text(encoding="utf-8").strip() if vp.is_file() else "3.2.7"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


_WINDOWS_PASSTHROUGH_ENV = (
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "USERPROFILE",
    "HOMEDRIVE",
    "HOMEPATH",
    "TEMP",
    "TMP",
    "APPDATA",
    "LOCALAPPDATA",
    "PATHEXT",
    "PROGRAMDATA",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
)


def _build_clean_env(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    env: Dict[str, str] = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(Path.home()),
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    }
    for key in _WINDOWS_PASSTHROUGH_ENV:
        val = os.environ.get(key)
        if val is not None:
            env[key] = val
    if extra:
        env.update(extra)
    return env


def _venv_python(venv_dir: Path) -> Path:
    if platform.system().lower() == "windows":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def _default_install_home() -> Path:
    return Path.home() / ".osmanlica-uzmani"


def _default_skills_dir(client: str = "antigravity") -> Path:
    if client == "codex":
        return Path.home() / ".codex" / "skills" / "osmanlica-uzmani"
    if client == "claude":
        return Path.home() / ".claude" / "skills" / "osmanlica-uzmani"
    if client == "gemini":
        return Path.home() / ".gemini" / "skills" / "osmanlica-uzmani"
    return Path.home() / ".gemini" / "config" / "skills" / "osmanlica-uzmani"


def _default_mcp_config(client: str = "antigravity") -> Path:
    if client == "codex":
        return Path.home() / ".codex" / "config.toml"
    if client == "claude":
        return Path.home() / ".claude.json"
    if client == "gemini":
        return Path.home() / ".gemini" / "settings.json"
    return Path.home() / ".gemini" / "config" / "mcp_config.json"


def _load_release_manifest() -> Dict[str, Any]:
    mp = REPO_ROOT / "db_release_manifest.json"
    if mp.is_file():
        return json.loads(mp.read_text(encoding="utf-8"))
    return {}


def _load_toml_parser(
    pip_find_links: Optional[Path] = None,
    allow_bootstrap: bool = True,
) -> Any:
    """
    Gerçek TOML 1.0 ayrıştırıcısını (tomllib veya tomli) yükler.
    Python 3.9 ve 3.10'da kurulum öncesi doğrulama aşamasında tomli sistem Python'ında
    yoksa sistem Python'ına dokunmadan önce pip._vendor.tomli'yi, gerekirse geçici
    izole dizine kurulan tomli paketini yükler. Hiçbiri erişilemezse fail-closed hata verir.
    """
    global _TOML_BOOTSTRAP_DIR
    try:
        import tomllib  # type: ignore

        return tomllib
    except ImportError:
        pass

    try:
        import tomli  # type: ignore

        return tomli
    except ImportError:
        pass

    try:
        from pip._vendor import tomli as pip_tomli  # type: ignore

        return pip_tomli
    except ImportError:
        pass

    if allow_bootstrap and sys.version_info < (3, 11):
        if _TOML_BOOTSTRAP_DIR is None or not _TOML_BOOTSTRAP_DIR.is_dir():
            tmp_dir = Path(tempfile.mkdtemp(prefix="osmanlica_tomli_bootstrap_"))
            atexit.register(shutil.rmtree, str(tmp_dir), True)
            pip_cmd = [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--quiet",
                "--disable-pip-version-check",
                "--no-deps",
                "--target",
                str(tmp_dir),
            ]
            if pip_find_links is not None:
                pip_cmd.extend(["--no-index", "--find-links", str(pip_find_links)])
            pip_cmd.append("tomli>=2.0.1")
            proc = subprocess.run(pip_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if proc.returncode == 0:
                _TOML_BOOTSTRAP_DIR = tmp_dir
                tmp_str = str(tmp_dir)
                if tmp_str not in sys.path:
                    sys.path.insert(0, tmp_str)
                try:
                    import tomli  # type: ignore

                    return tomli
                except ImportError:
                    pass
            else:
                shutil.rmtree(tmp_dir, ignore_errors=True)

    raise RuntimeError(
        "Codex config.toml doğrulaması için gerçek TOML ayrıştırıcısı (Python 3.11+ tomllib "
        "veya Python 3.9/3.10 için tomli) yüklenemedi; güvenli olmayan satır denetimine geri dönülmez."
    )


def _parse_and_validate_toml(
    text: str,
    *,
    pip_find_links: Optional[Path] = None,
    allow_bootstrap: bool = True,
) -> Dict[str, Any]:
    """TOML yapılandırmasını yalnızca gerçek tomllib/tomli ayrıştırıcısı ile doğrular ve dict döndürür."""
    parser_mod = _load_toml_parser(pip_find_links=pip_find_links, allow_bootstrap=allow_bootstrap)
    parsed = parser_mod.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("TOML kök nesnesi tablo (dict) olmalıdır.")
    return parsed


def _strip_codex_managed_block(text: str) -> str:
    """Codex config.toml içindeki yalnızca public kurulum tarafından yönetilen bloğu kaldırır."""
    return re.sub(
        rf"\n?{re.escape(CODEX_BEGIN_MARKER)}.*?{re.escape(CODEX_END_MARKER)}\n?",
        "\n",
        text,
        flags=re.S,
    )


def _has_codex_mcp_server(parsed_toml: Dict[str, Any], server_name: str = MCP_SERVER_NAME) -> bool:
    """Ayrıştırılmış TOML verisi üzerinden mcp_servers.<server_name> kaydını güvenli biçimde tespit eder."""
    mcp_servers = parsed_toml.get("mcp_servers")
    return isinstance(mcp_servers, dict) and server_name in mcp_servers


def _verify_source_manifest() -> Dict[str, Any]:
    """
    Kurulum öncesi kaynak paketin manifest_public.sha256 bütünlüğünü ZORUNLU doğrular.
    Eksik, boş, eksik kapsamlı, tekrarlanan kayıtlı, dizin dışına çıkan veya geçersiz
    SHA-256 değerine sahip manifest kesinlikle reddedilir.
    """
    mp = REPO_ROOT / "manifest_public.sha256"
    if not mp.is_file():
        raise FileNotFoundError(
            f"Zorunlu kaynak manifest dosyası eksik: {mp.name}. Doğrulanmamış paket kurulamaz."
        )
    raw_lines = [ln.strip() for ln in mp.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not raw_lines:
        raise ValueError("manifest_public.sha256 boş olamaz; kurulum reddedildi.")

    repo_root_resolved = REPO_ROOT.resolve()
    seen_rels = set()
    checked = 0
    for line in raw_lines:
        parts = line.split("  ", 1)
        if len(parts) != 2:
            raise ValueError(f"Geçersiz manifest satırı: {line}")
        exp_sha, rel = parts[0].strip(), parts[1].strip()
        if not _SHA256_HEX_RE.fullmatch(exp_sha):
            raise ValueError(f"Geçersiz SHA-256 biçimi ({rel}): {exp_sha}")
        if not rel or rel.startswith("/") or rel.startswith("\\") or ".." in Path(rel).parts or ":" in rel:
            raise ValueError(f"Güvensiz veya dizin dışına çıkan manifest yolu reddedildi: {rel}")
        if rel in seen_rels:
            raise ValueError(f"Tekrarlanan manifest kaydı reddedildi: {rel}")
        seen_rels.add(rel)

        # Pre-resolve symlink kontrolü: yolun kendisi ve tüm ara dizin bileşenleri symlink olamaz!
        raw_fp = REPO_ROOT / rel
        walk_p = REPO_ROOT
        for part in Path(rel).parts:
            walk_p = walk_p / part
            if walk_p.is_symlink():
                raise ValueError(f"Symlink içeren manifest yolu reddedildi: {rel}")

        fp = raw_fp.resolve()
        try:
            fp.relative_to(repo_root_resolved)
        except ValueError as exc:
            raise ValueError(f"Manifest yolu kaynak dizin dışına çıkıyor: {rel}") from exc
        if raw_fp.is_symlink() or fp.is_symlink() or not fp.is_file():
            raise FileNotFoundError(f"Manifest dosyası eksik veya geçersiz: {rel}")
        actual = _sha256_file(fp)
        if actual.lower() != exp_sha.lower():
            raise ValueError(f"Kaynak dosya SHA-256 uyuşmazlığı ({rel}): {actual} != {exp_sha}")
        checked += 1

    required_set = set(REQUIRED_MANIFEST_FILES)
    allowed_set = required_set | set(OPTIONAL_LOCAL_BUNDLE_FILES)
    missing_required = sorted(required_set - seen_rels)
    if missing_required:
        raise ValueError(f"Eksik kapsamlı manifest reddedildi; eksik zorunlu dosyalar ({len(missing_required)}): {missing_required[:5]}")
    unexpected_entries = sorted(seen_rels - allowed_set)
    if unexpected_entries:
        raise ValueError(f"Beklenmeyen manifest kaydı reddedildi: {unexpected_entries[:5]}")

    return {"verified": True, "checked_files": checked}


def _read_managed_marker(path: Path) -> Optional[Dict[str, Any]]:
    marker = path / MANAGED_MARKER_FILENAME
    if not marker.is_file():
        return None
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("managed_by") == MANAGED_BY_ID:
            return data
    except Exception:
        pass
    return None


def _is_managed_dir(path: Path) -> bool:
    return _read_managed_marker(path) is not None


def _guard_existing_private_installation(
    install_home: Path,
    skill_dir: Path,
    mcp_config_path: Path,
    client: str,
    force: bool = False,
    pip_find_links: Optional[Path] = None,
) -> None:
    """Mevcut özel/manuel kurulumların üzerine sessizce yazılmasını engeller."""
    if client == "gemini":
        data = _read_gemini_config(mcp_config_path)
        servers = data.get("mcpServers", {})
        if MCP_SERVER_NAME in servers and not _is_managed_gemini_entry(servers[MCP_SERVER_NAME], install_home):
            if not force:
                raise PermissionError(
                    f"Mevcut manuel Gemini CLI MCP kaydı korunuyor ({mcp_config_path}); "
                    "önce ayrı bir yedek alın veya farklı ayar dosyası seçin."
                )
    if force:
        return
    if install_home.exists() and any(install_home.iterdir()) and not _is_managed_dir(install_home):
        raise PermissionError(
            f"Mevcut yönetilmeyen kurulum dizini tespit edildi ({install_home}). "
            f"Özel kurulumun üzerine sessizce yazılmaz; devam etmek için --force verin."
        )
    if skill_dir.exists() and any(skill_dir.iterdir()) and not _is_managed_dir(skill_dir):
        raise PermissionError(
            f"Mevcut özel/manuel skill dizini tespit edildi ({skill_dir}). "
            f"Üzerine sessizce yazılmaz; korumak için başka hedef seçin veya --force verin."
        )
    if client in ("antigravity", "claude") and mcp_config_path.is_file():
        raw = mcp_config_path.read_text(encoding="utf-8").strip()
        if raw:
            data = json.loads(raw)
            existing = (data.get("mcpServers") or {}).get(MCP_SERVER_NAME)
            if isinstance(existing, dict):
                env_map = existing.get("env") or {}
                if str(env_map.get("OSMANLICA_PUBLIC_ONLY", "")).strip() != "1":
                    raise PermissionError(
                        f"Mevcut özel MCP kaydı ({MCP_SERVER_NAME}) tespit edildi ({mcp_config_path}). "
                        f"Özel kurulum korunuyor; üzerine yazmak için --force verin."
                    )
    elif client == "codex" and mcp_config_path.is_file():
        raw = mcp_config_path.read_text(encoding="utf-8")
        if raw.strip():
            parsed_full = _parse_and_validate_toml(raw, pip_find_links=pip_find_links)
            # Yönetilen bloğu geçici çıkarıp ayrıştırılmış TOML üzerinden özel MCP kaydı var mı bak
            without_managed = _strip_codex_managed_block(raw)
            parsed_without_managed = (
                _parse_and_validate_toml(without_managed, pip_find_links=pip_find_links)
                if without_managed.strip()
                else {}
            )
            if _has_codex_mcp_server(parsed_without_managed):
                raise PermissionError(
                    f"Codex config.toml içinde mevcut özel [{MCP_SERVER_NAME}] MCP kaydı tespit edildi ({mcp_config_path}). "
                    f"Özel kurulumun üzerine yazılmaz ve yinelenen başlık oluşturulmaz; zorlamak için --force verin."
                )
            if CODEX_BEGIN_MARKER in raw and _has_codex_mcp_server(parsed_full):
                existing_srv = (parsed_full.get("mcp_servers") or {}).get(MCP_SERVER_NAME)
                env_map = existing_srv.get("env") if isinstance(existing_srv, dict) else None
                if not isinstance(env_map, dict) or str(env_map.get("OSMANLICA_PUBLIC_ONLY", "")).strip() != "1":
                    raise PermissionError(
                        f"Codex config.toml içindeki [{MCP_SERVER_NAME}] kaydı public işaretli değil ({mcp_config_path}). "
                        f"Özel kurulum korunuyor; zorlamak için --force verin."
                    )


def _write_managed_marker(
    target_dir: Path,
    install_home: Path,
    db_path: Path,
    db_sha256: str,
    client: str,
    skill_dir: Optional[Path] = None,
    mcp_config_path: Optional[Path] = None,
) -> None:
    prev = _read_managed_marker(target_dir) or {}
    installed_clients = dict(prev.get("installed_clients") or {})
    if target_dir.resolve() == install_home.resolve():
        installed_clients[client] = {
            "skill_dir": str(skill_dir.resolve()) if skill_dir else "",
            "mcp_config": str(mcp_config_path.resolve()) if mcp_config_path else "",
        }
    marker = {
        "managed_by": MANAGED_BY_ID,
        "version": _read_version(),
        "client": client,
        "install_home": str(install_home.resolve()),
        "db_path": str(db_path.resolve()),
        "db_sha256": db_sha256,
        "installed_clients": installed_clients,
    }
    (target_dir / MANAGED_MARKER_FILENAME).write_text(
        json.dumps(marker, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def _verify_sqlite_db(db_path: Path, install_home: Path, expected_db_sha256: Optional[str] = None) -> str:
    actual_sha = _sha256_file(db_path)
    if expected_db_sha256 and actual_sha.lower() != expected_db_sha256.strip().lower():
        raise ValueError(f"Açılmış DB SHA-256 uyuşmazlığı: {actual_sha} != {expected_db_sha256}")

    conn = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        qc = conn.execute("PRAGMA quick_check").fetchone()[0]
        if qc != "ok":
            raise RuntimeError(f"SQLite quick_check başarısız: {qc}")
        soz = conn.execute("SELECT COUNT(*) FROM sozluk").fetchone()[0]
        if soz <= 0:
            raise RuntimeError("Public veritabanında sozluk tablosu boş.")
        # osmanlica_core public DB güvenlik politikası doğrulaması
        core_dir = str(install_home.resolve())
        if core_dir not in sys.path:
            sys.path.insert(0, core_dir)
        import osmanlica_core
        osmanlica_core.verify_db_allowed_for_profile(
            conn, "public_local", db_path=db_path, expected_sha256=expected_db_sha256
        )
    finally:
        conn.close()
    return actual_sha


def _install_database(
    install_home: Path,
    db_source: Optional[Path] = None,
    db_url: Optional[str] = None,
    release_base_url: Optional[str] = None,
    expected_gz_sha256: Optional[str] = None,
    expected_db_sha256: Optional[str] = None,
    require_sha256: bool = True,
) -> Tuple[Path, str]:
    target_db = install_home / "data" / "osmanlica_public_kb.db"
    target_db.parent.mkdir(parents=True, exist_ok=True)
    rel_manifest = _load_release_manifest()
    version = _read_version()

    exp_gz_sha = expected_gz_sha256 or rel_manifest.get("gz_sha256")
    exp_db_sha = expected_db_sha256 or rel_manifest.get("db_sha256")

    # 1. Yerel kaynak varsa doğrudan veya .gz açarak kopyala
    src_local = db_source
    # Reuse only the verified clone, never accept a stale database on update.
    if not (src_local or db_url or release_base_url or expected_gz_sha256) and exp_db_sha and target_db.is_file():
        if not target_db.is_symlink() and _sha256_file(target_db) == exp_db_sha:
            return target_db, _verify_sqlite_db(target_db, install_home, exp_db_sha)
    if src_local is None and not db_url and not release_base_url:
        cand_db = REPO_ROOT / "data" / "osmanlica_public_kb.db"
        cand_gz = REPO_ROOT / "data" / "osmanlica_public_kb.db.gz"
        if cand_db.is_file():
            src_local = cand_db
        elif cand_gz.is_file():
            src_local = cand_gz

    resolved_url = db_url
    if src_local is None and not resolved_url:
        if release_base_url:
            resolved_url = release_base_url.rstrip("/") + "/osmanlica_public_kb.db.gz"
        elif rel_manifest.get("release_url"):
            resolved_url = str(rel_manifest["release_url"])
        else:
            resolved_url = DEFAULT_RELEASE_URL_TEMPLATE.format(version=version)

    tmp_db = target_db.parent / f".osmanlica_public_kb.db.tmp_{os.getpid()}"
    try:
        if src_local is not None:
            if not src_local.is_file():
                raise FileNotFoundError(f"Veritabanı kaynağı bulunamadı: {src_local}")
            if src_local.suffix == ".gz":
                if require_sha256 and not exp_gz_sha:
                    raise ValueError("Varsayılan kurulumda .db.gz için SHA-256 zorunludur.")
                if exp_gz_sha:
                    actual_gz_sha = _sha256_file(src_local)
                    if actual_gz_sha.lower() != str(exp_gz_sha).strip().lower():
                        raise ValueError(f"DB .gz SHA-256 uyuşmazlığı: {actual_gz_sha} != {exp_gz_sha}")
                with gzip.open(src_local, "rb") as f_in, tmp_db.open("wb") as f_out:
                    shutil.copyfileobj(f_in, f_out, length=1024 * 1024)
            else:
                if require_sha256 and not exp_db_sha:
                    # Yerel ham DB manifestten doğrulanmışsa veya açıkça verildiyse geçer
                    pass
                shutil.copy2(src_local, tmp_db)
        elif resolved_url:
            if require_sha256 and not exp_gz_sha:
                raise ValueError("Uzak Release indirmesinde .db.gz SHA-256 doğrulaması zorunludur.")
            tmp_gz = target_db.parent / f".download_{os.getpid()}.db.gz"
            try:
                req = urllib.request.Request(resolved_url, headers={"User-Agent": f"osmanlica-uzmani-installer/{version}"})
                with urllib.request.urlopen(req, timeout=120) as resp, tmp_gz.open("wb") as out_f:
                    shutil.copyfileobj(resp, out_f, length=1024 * 1024)
                if exp_gz_sha:
                    actual_sha = _sha256_file(tmp_gz)
                    if actual_sha.lower() != str(exp_gz_sha).strip().lower():
                        raise ValueError(f"İndirilen DB .gz SHA-256 uyuşmazlığı: {actual_sha} != {exp_gz_sha}")
                with gzip.open(tmp_gz, "rb") as f_in, tmp_db.open("wb") as f_out:
                    shutil.copyfileobj(f_in, f_out, length=1024 * 1024)
            finally:
                tmp_gz.unlink(missing_ok=True)
        else:
            raise FileNotFoundError("Ne yerel public DB ne de Release adresi bulunamadı.")

        actual_db_sha = _verify_sqlite_db(tmp_db, install_home, expected_db_sha256=exp_db_sha)
        tmp_db.replace(target_db)
    except Exception:
        tmp_db.unlink(missing_ok=True)
        raise

    return target_db, actual_db_sha


def _is_filesystem_root(p: Path) -> bool:
    return str(p) in ("/", "\\") or p == p.parent or len(p.parts) <= 1


def _toml_escape_basic(val: str) -> str:
    return json.dumps(str(val), ensure_ascii=False)[1:-1]


def _default_allowed_image_roots(install_home: Path) -> str:
    work_dir = (install_home / "work").resolve()
    roots = [
        work_dir,
        (Path.home() / "Desktop").resolve(),
        (Path.home() / "Documents").resolve(),
        (Path.home() / "Downloads").resolve(),
        Path(tempfile.gettempdir()).resolve(),
    ]
    uniq: List[str] = []
    for r in roots:
        rs = str(r)
        if not _is_filesystem_root(r) and rs not in uniq:
            uniq.append(rs)
    return os.pathsep.join(uniq)


def _read_gemini_config(config_path: Path) -> Dict[str, Any]:
    """Gemini CLI user settings: malformed/ambiguous settings are never overwritten."""
    if config_path.is_symlink():
        raise ValueError(f"Gemini CLI ayar dosyası sembolik bağlantı: {config_path}")
    if not config_path.exists():
        return {}
    if not config_path.is_file():
        raise ValueError(f"Gemini CLI ayar yolu dosya değil: {config_path}")

    def unique_object(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
        obj: Dict[str, Any] = {}
        for key, val in pairs:
            if key in obj:
                raise ValueError(f"Gemini CLI ayarlarında yinelenen JSON anahtarı: {key}")
            obj[key] = val
        return obj

    def invalid_constant(value: str) -> Any:
        raise ValueError(f"Gemini CLI ayarlarında geçersiz JSON değeri: {value}")

    raw = config_path.read_text(encoding="utf-8-sig")
    data = json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    if not isinstance(data, dict) or (
        "mcpServers" in data and not isinstance(data["mcpServers"], dict)
    ):
        raise ValueError(f"Gemini CLI ayar yapısı geçersiz: {config_path}")
    return data


def _is_managed_gemini_entry(entry: Any, install_home: Optional[Path] = None) -> bool:
    if not isinstance(entry, dict) or not isinstance(entry.get("env"), dict):
        return False
    env = entry["env"]
    if (
        env.get(GEMINI_MANAGED_ENV) != MANAGED_BY_ID
        or env.get("OSMANLICA_PROFILE") != "public_local"
        or env.get("OSMANLICA_PUBLIC_ONLY") != "1"
    ):
        return False
    if install_home is not None:
        home = env.get("OSMANLICA_HOME")
        if not isinstance(home, str) or not home:
            return False
        if Path(home).resolve() != install_home.resolve():
            return False
        args = entry.get("args")
        if not isinstance(args, list) or not args or not isinstance(args[0], str):
            return False
        if Path(args[0]).resolve() != (install_home / "osmanlica_mcp_server.py").resolve():
            return False
    return True


def _write_gemini_config(config_path: Path, data: Dict[str, Any]) -> None:
    """Atomic replacement; keep the existing file mode."""
    config_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".osmanlica-", suffix=".json", dir=config_path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
        if config_path.is_file():
            shutil.copymode(config_path, temp_path)
        os.replace(temp_path, config_path)
    finally:
        temp_path.unlink(missing_ok=True)


def _update_gemini_mcp_config(
    config_path: Path, python_bin: Path, mcp_server_py: Path, install_home: Path,
    force: bool = False,
) -> None:
    data = _read_gemini_config(config_path)
    servers = data.setdefault("mcpServers", {})
    existing = servers.get(MCP_SERVER_NAME)
    managed = _is_managed_gemini_entry(existing, install_home)
    if MCP_SERVER_NAME in servers and not managed and not force:
        raise PermissionError(f"Mevcut manuel Gemini CLI MCP kaydı korunuyor: {config_path}")
    entry = dict(existing) if managed else {}
    # Remove stale alternative transports (which would override stdio).
    entry.pop("url", None)
    entry.pop("httpUrl", None)
    entry["command"] = str(python_bin.absolute())
    entry["args"] = [str(mcp_server_py.absolute())]
    # Preserve existing user policy and additional environment values on managed updates.
    entry.setdefault("trust", False)
    env = dict(entry.get("env", {}))
    env.update({
        GEMINI_MANAGED_ENV: MANAGED_BY_ID,
        "OSMANLICA_HOME": str(install_home.resolve()),
        "OSMANLICA_PROFILE": "public_local",
        "OSMANLICA_PUBLIC_ONLY": "1",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    })
    env.setdefault("OSMANLICA_ALLOWED_IMAGE_ROOTS", _default_allowed_image_roots(install_home))
    entry["env"] = env
    servers[MCP_SERVER_NAME] = entry
    _write_gemini_config(config_path, data)


def _update_json_mcp_config(mcp_config_path: Path, python_bin: Path, mcp_server_py: Path, install_home: Path) -> None:
    mcp_config_path.parent.mkdir(parents=True, exist_ok=True)
    data: Dict[str, Any] = {}
    if mcp_config_path.is_file():
        raw = mcp_config_path.read_text(encoding="utf-8").strip()
        if raw:
            data = json.loads(raw)
    if "mcpServers" not in data or not isinstance(data["mcpServers"], dict):
        data["mcpServers"] = {}
    allowed_roots = _default_allowed_image_roots(install_home)
    old = data["mcpServers"].get(MCP_SERVER_NAME) or {}
    env = old.get("env") or {}
    if env.get("OSMANLICA_PUBLIC_ONLY") != "1":
        old, env = {}, {}
    data["mcpServers"][MCP_SERVER_NAME] = {
        **{k: v for k, v in old.items() if k not in ("url", "httpUrl")},
        "command": str(python_bin),
        "args": [str(mcp_server_py)],
        "env": {
            **env,
            "OSMANLICA_HOME": str(install_home.resolve()),
            "OSMANLICA_PROFILE": "public_local",
            "OSMANLICA_PUBLIC_ONLY": "1",
            "OSMANLICA_ALLOWED_IMAGE_ROOTS": env.get("OSMANLICA_ALLOWED_IMAGE_ROOTS", allowed_roots),
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
        },
    }
    mcp_config_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _update_codex_toml_config(
    toml_path: Path,
    python_bin: Path,
    mcp_server_py: Path,
    install_home: Path,
    force: bool = False,
    pip_find_links: Optional[Path] = None,
) -> None:
    toml_path.parent.mkdir(parents=True, exist_ok=True)
    existing = toml_path.read_text(encoding="utf-8") if toml_path.is_file() else ""
    if existing.strip():
        _parse_and_validate_toml(existing, pip_find_links=pip_find_links)
    cleaned = _strip_codex_managed_block(existing)
    parsed_without_managed = (
        _parse_and_validate_toml(cleaned, pip_find_links=pip_find_links) if cleaned.strip() else {}
    )
    if _has_codex_mcp_server(parsed_without_managed):
        if not force:
            raise PermissionError(
                f"Codex config.toml içinde mevcut özel [{MCP_SERVER_NAME}] kaydı korunuyor: {toml_path}"
            )
        # --force verildiğinde yinelenen başlık oluşturmamak için eski bölümü temizle
        cleaned = _CODEX_FORCE_REMOVE_RE.sub("", cleaned)
        parsed_without_managed = (
            _parse_and_validate_toml(cleaned, pip_find_links=pip_find_links) if cleaned.strip() else {}
        )
    cleaned = cleaned.rstrip()
    py_esc = _toml_escape_basic(str(python_bin))
    srv_esc = _toml_escape_basic(str(mcp_server_py))
    previous = {}
    if CODEX_BEGIN_MARKER in existing:
        config = _parse_and_validate_toml(existing, pip_find_links=pip_find_links)
        previous = config.get("mcp_servers", {}).get(MCP_SERVER_NAME, {})
    prev_approval = previous.get("default_tools_approval_mode")
    env = dict(previous.get("env") or {})
    env.setdefault("OSMANLICA_ALLOWED_IMAGE_ROOTS", _default_allowed_image_roots(install_home))
    env.update(OSMANLICA_HOME=str(install_home.resolve()), OSMANLICA_PROFILE="public_local",
               OSMANLICA_PUBLIC_ONLY="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    fields = ", ".join(f'{json.dumps(k, ensure_ascii=False)} = "{_toml_escape_basic(v)}"'
                       for k, v in env.items())
    approval_line = f'default_tools_approval_mode = "{_toml_escape_basic(prev_approval)}"\n' if prev_approval else ""
    block = (
        f"\n\n{CODEX_BEGIN_MARKER}\n"
        f"[mcp_servers.{MCP_SERVER_NAME}]\n"
        f"{approval_line}"
        f'command = "{py_esc}"\n'
        f'args = ["{srv_esc}"]\n'
        f'env = {{ {fields} }}\n'
        f"{CODEX_END_MARKER}\n"
    )
    final_toml = (cleaned + block).lstrip("\n")
    parsed_final = _parse_and_validate_toml(final_toml, pip_find_links=pip_find_links)
    # Diğer tüm Codex ayarlarının ve MCP sunucularının birebir korunduğunu doğrula
    for k, v in parsed_without_managed.items():
        if k == "mcp_servers":
            continue
        if parsed_final.get(k) != v:
            raise RuntimeError(f"Codex config.toml güncellemesi mevcut '{k}' ayarını bozdu; yazma iptal edildi.")
    prev_servers = parsed_without_managed.get("mcp_servers")
    if isinstance(prev_servers, dict):
        final_servers = parsed_final.get("mcp_servers") or {}
        for srv_k, srv_v in prev_servers.items():
            if srv_k == MCP_SERVER_NAME:
                continue
            if final_servers.get(srv_k) != srv_v:
                raise RuntimeError(
                    f"Codex config.toml güncellemesi mevcut '{srv_k}' MCP kaydını bozdu; yazma iptal edildi."
                )
    toml_path.write_text(final_toml, encoding="utf-8")


def _remove_from_mcp_config(
    mcp_config_path: Path, client: str = "antigravity", install_home: Optional[Path] = None
) -> bool:
    if client == "gemini":
        data = _read_gemini_config(mcp_config_path)
        servers = data.get("mcpServers", {})
        if not _is_managed_gemini_entry(servers.get(MCP_SERVER_NAME), install_home):
            return False
        del servers[MCP_SERVER_NAME]
        _write_gemini_config(mcp_config_path, data)
        return True
    if not mcp_config_path.is_file():
        return False
    if client == "codex":
        raw = mcp_config_path.read_text(encoding="utf-8")
        if CODEX_BEGIN_MARKER not in raw:
            return False
        cleaned = re.sub(
            rf"\n?{re.escape(CODEX_BEGIN_MARKER)}.*?{re.escape(CODEX_END_MARKER)}\n?",
            "\n",
            raw,
            flags=re.S,
        ).strip()
        mcp_config_path.write_text((cleaned + "\n") if cleaned else "", encoding="utf-8")
        return True

    raw = mcp_config_path.read_text(encoding="utf-8").strip()
    if not raw:
        return False
    data = json.loads(raw)
    servers = data.get("mcpServers")
    if isinstance(servers, dict) and MCP_SERVER_NAME in servers:
        # Yalnızca public kurulumun oluşturduğu kaydı sil; özel MCP kaydına dokunma!
        env_map = (servers[MCP_SERVER_NAME] or {}).get("env") or {}
        if str(env_map.get("OSMANLICA_PUBLIC_ONLY", "")).strip() != "1":
            return False
        del servers[MCP_SERVER_NAME]
        mcp_config_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return True
    return False


def _resolve_real_python() -> str:
    """Symlinkli uv/pyenv Python yerine ../lib/pythonX.Y yanındaki gerçek yorumlayıcıyı döndürür."""
    return os.path.realpath(sys.executable)


def _venv_is_healthy(venv_dir: Path) -> bool:
    py_bin = _venv_python(venv_dir)
    if not py_bin.is_file():
        return False
    try:
        chk = subprocess.run(
            [str(py_bin), "-c", "import encodings, sys; print(sys.prefix)"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        return chk.returncode == 0
    except Exception:
        return False


def _configure_venv_pth(py_bin: Path, install_home: Path) -> None:
    """İzole .venv'in site-packages dizinine install_home yolunu ekler."""
    proc = subprocess.run(
        [str(py_bin), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    purelib = Path(proc.stdout.strip())
    if purelib.is_dir():
        (purelib / "osmanlica_public.pth").write_text(str(install_home.resolve()) + "\n", encoding="utf-8")


def _run_smoke_test(
    python_bin: Path,
    install_home: Path,
    skill_dir: Path,
    check_imaging_deps: bool = True,
) -> Dict[str, Any]:
    mcp_py = install_home / "osmanlica_mcp_server.py"
    env = _build_clean_env(
        {
            "OSMANLICA_HOME": str(install_home.resolve()),
            "OSMANLICA_PROFILE": "public_local",
            "OSMANLICA_PUBLIC_ONLY": "1",
        }
    )
    # 1. MCP smoke: initialize + tools/list (17) + TÜM 17 aracın fonksiyonel testi
    expected_tools = {
        "belge_hazirla",
        "satir_bol",
        "bolge_yakinlastir",
        "metin_dogrula",
        "rasm_ara",
        "satir_rasm_coz",
        "duzeltme_kaydet",
        "gorsel_kelime_ara",
        "satir_htr_oku",
        "bilgi_bankasi_ara",
        "yer_adi_ara",
        "ibare_ara",
        "olcu_sikke_fon_ara",
        "siyakat_coz",
        "ebced_hesapla",
        "takvim_cevir",
        "pagexml_iiif_islem",
    }
    smoke_tmp = Path(tempfile.mkdtemp(prefix="osmanlica_smoke_"))
    try:
        smoke_img = smoke_tmp / "smoke_doc.png"
        _pil_script = (
            "import sys; from PIL import Image, ImageDraw; "
            "im = Image.new('RGB', (600, 240), (242, 236, 222)); "
            "dr = ImageDraw.Draw(im); "
            "dr.line([(60, 80), (540, 80)], fill=(30, 25, 20), width=6); "
            "dr.line([(60, 150), (540, 150)], fill=(30, 25, 20), width=6); "
            "im.save(sys.argv[1], format='PNG')"
        )
        subprocess.run([str(python_bin), "-c", _pil_script, str(smoke_img)], check=True, env=env)

        env["OSMANLICA_FEEDBACK_DB"] = str(smoke_tmp / "feedback_smoke.db")
        env["OSMANLICA_ALLOWED_IMAGE_ROOTS"] = str(smoke_tmp)
        env["OSMANLICA_HTR_DISABLE_AUTO_AZRA"] = "1"
        ver_file = install_home / "VERSION"
        expected_version = ver_file.read_text(encoding="utf-8").strip() if ver_file.is_file() else ""

        tool_calls = [
            ("belge_hazirla", {"dosya_yolu": str(smoke_img), "outdir": str(smoke_tmp / "belge_out"), "max_inline_images": 1, "kayipsiz": True}),
            ("satir_bol", {"dosya_yolu": str(smoke_img), "outdir": str(smoke_tmp / "satir_out"), "max_inline_images": 1, "kayipsiz": True}),
            ("bolge_yakinlastir", {"dosya_yolu": str(smoke_img), "x1_yuzde": 5, "y1_yuzde": 20, "x2_yuzde": 95, "y2_yuzde": 80, "outdir": str(smoke_tmp / "zoom_out"), "kayipsiz": True}),
            ("satir_htr_oku", {"dosya_yolu": str(smoke_img), "hat_turu": "rika"}),
            ("bilgi_bankasi_ara", {"sorgu": "ferman", "limit": 3}),
            ("rasm_ara", {"query": "دولت", "limit": 3}),
            ("satir_rasm_coz", {"satir_arapca": "دولت عليه", "hat_turu": "rika", "beam_width": 4, "per_token_k": 5}),
            ("duzeltme_kaydet", {"dogru_latin": "devlet", "yanlis_okuma": "dovlet", "dogru_arapca": "دولت", "rasm_iskelet": "دولٮ", "hat_turu": "rika", "gorsel_yolu": str(smoke_img), "uzman_onayi": True, "uzman_kimligi": "kurulum-smoke"}),
            ("gorsel_kelime_ara", {"sorgu_latin": "devlet", "hat_turu": "rika", "limit": 3}),
            ("yer_adi_ara", {"term": "Selanik", "limit": 3}),
            ("ibare_ara", {"query": "devlet", "limit": 3}),
            ("olcu_sikke_fon_ara", {"metin": "ŞD"}),
            ("siyakat_coz", {"dizi": "5+20"}),
            ("ebced_hesapla", {"metin": "دولت"}),
            ("takvim_cevir", {"hicri": "1314-1-1"}),
            ("metin_dogrula", {"metin": "Devlet-i Aliyye fermanı", "okuma_a": "Devlet-i Aliyye", "okuma_b": "Devlet-i Aliyye"}),
            ("pagexml_iiif_islem", {"islem": "parse_iiif", "manifest_json": {"@context": "http://iiif.io/api/presentation/3/context.json", "items": []}}),
        ]
        reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "kurulum-smoke", "version": "1.0"}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        ]
        for idx, (tname, targs) in enumerate(tool_calls, start=3):
            reqs.append({"jsonrpc": "2.0", "id": idx, "method": "tools/call", "params": {"name": tname, "arguments": targs}})

        payload = "\n".join(json.dumps(r, ensure_ascii=False) for r in reqs) + "\n"
        proc = subprocess.run(
            [str(python_bin), str(mcp_py)],
            input=payload,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"MCP smoke testi başarısız: {proc.stderr}")
        resps = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
        if len(resps) != len(reqs):
            raise RuntimeError(f"Beklenen {len(reqs)} MCP yanıtı, alınan: {len(resps)}")

        init_info = resps[0].get("result", {}).get("serverInfo", {})
        if expected_version and init_info.get("version") != expected_version:
            raise RuntimeError(f"MCP sürüm uyuşmazlığı: beklenen={expected_version}, gelen={init_info.get('version')}")

        tools = resps[1].get("result", {}).get("tools", [])
        found_tool_names = {t.get("name") for t in tools}
        if len(tools) != 17 or found_tool_names != expected_tools:
            raise RuntimeError(
                f"Beklenen 17 MCP aracı ({sorted(expected_tools)}), bulunan ({len(tools)}): {sorted(found_tool_names)}"
            )

        by_name: Dict[str, Dict[str, Any]] = {}
        for idx, (tname, _) in enumerate(tool_calls, start=2):
            resp = resps[idx]
            result_obj = resp.get("result") or {}
            if result_obj.get("isError"):
                raise RuntimeError(f"MCP aracı hata döndürdü ({tname}): {result_obj.get('content')}")
            txt = (result_obj.get("content") or [{}])[0].get("text", "{}")
            by_name[tname] = json.loads(txt)

        if "error" in by_name["bilgi_bankasi_ara"] or not by_name["bilgi_bankasi_ara"].get("sozluk"):
            raise RuntimeError(f"bilgi_bankasi_ara smoke sonucu hatalı: {by_name['bilgi_bankasi_ara']}")
        if by_name["rasm_ara"].get("puanlayici_surumu") != "v2.5.2":
            raise RuntimeError(f"rasm_ara v2.5.2 puanlayıcı kullanmıyor: {by_name['rasm_ara'].get('puanlayici_surumu')}")
        if "error" in by_name["metin_dogrula"] or "dogrulama" not in by_name["metin_dogrula"] or "konsensus" not in by_name["metin_dogrula"]:
            raise RuntimeError(f"metin_dogrula smoke sonucu hatalı: {by_name['metin_dogrula']}")
        if by_name["satir_htr_oku"].get("durum") not in ("yerel_model_yapilandirilmadi", "ok", "yerel_model_bulunamadi"):
            raise RuntimeError(f"satir_htr_oku smoke sonucu hatalı: {by_name['satir_htr_oku']}")
        if by_name["pagexml_iiif_islem"].get("iiif_version") != "3":
            raise RuntimeError(f"pagexml_iiif_islem smoke sonucu hatalı: {by_name['pagexml_iiif_islem']}")
    finally:
        shutil.rmtree(smoke_tmp, ignore_errors=True)

    # 2. Kurulu skill dizininden doğrudan CLI araçları smoke testi (OSMANLICA_HOME vermeden de çalışmalı!)
    cli_env = _build_clean_env()
    scripts_dir = skill_dir / "scripts"
    cli_checks: Dict[str, bool] = {}

    rasm_p = subprocess.run(
        [str(python_bin), str(scripts_dir / "rasm_ara.py"), "دولت", "--limit", "3"],
        env=cli_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=25,
    )
    if rasm_p.returncode != 0 or not rasm_p.stdout.strip() or "bulunamadı" in rasm_p.stderr.lower():
        raise RuntimeError(f"Kurulu skill rasm_ara.py başarısız: rc={rasm_p.returncode} err={rasm_p.stderr[:200]}")
    cli_checks["rasm_ara"] = True

    siy_p = subprocess.run(
        [str(python_bin), str(scripts_dir / "siyakat.py"), "coz", "5", "20"],
        env=cli_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    if siy_p.returncode != 0 or "25" not in siy_p.stdout:
        raise RuntimeError(f"Kurulu skill siyakat.py başarısız: {siy_p.stderr[:200]}")
    cli_checks["siyakat"] = True

    tak_p = subprocess.run(
        [str(python_bin), str(scripts_dir / "takvim_cevir.py"), "--hicri", "1314-1-1"],
        env=cli_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    if tak_p.returncode != 0 or not tak_p.stdout.strip():
        raise RuntimeError(f"Kurulu skill takvim_cevir.py başarısız: {tak_p.stderr[:200]}")
    cli_checks["takvim_cevir"] = True

    ebc_p = subprocess.run(
        [str(python_bin), str(scripts_dir / "ebced_hesapla.py"), "دولت"],
        env=cli_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    if ebc_p.returncode != 0 or not ebc_p.stdout.strip():
        raise RuntimeError(f"Kurulu skill ebced_hesapla.py başarısız: {ebc_p.stderr[:200]}")
    cli_checks["ebced_hesapla"] = True

    belge_p = subprocess.run(
        [str(python_bin), str(scripts_dir / "belge_hazirla.py"), "--help"],
        env=cli_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    if belge_p.returncode != 0:
        raise RuntimeError(f"Kurulu skill belge_hazirla.py --help başarısız: {belge_p.stderr[:200]}")
    cli_checks["belge_hazirla_help"] = True

    # 3. Görüntü işleme ve PDF bağımlılıkları (Pillow, NumPy, OpenCV, PyMuPDF)
    imaging_ok = False
    if check_imaging_deps:
        dep_p = subprocess.run(
            [str(python_bin), "-c", "import PIL, numpy, cv2, fitz; print('IMAGING_OK')"],
            env=cli_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        if dep_p.returncode != 0 or "IMAGING_OK" not in dep_p.stdout:
            raise RuntimeError(f"Görüntü/PDF bağımlılıkları eksik (Pillow/NumPy/OpenCV/PyMuPDF): {dep_p.stderr[:250]}")
        imaging_ok = True

    return {
        "tools_count": len(tools),
        "sample_hits": len(by_name["bilgi_bankasi_ara"].get("sozluk", [])),
        "cli_checks": cli_checks,
        "imaging_deps_ok": imaging_ok,
        "ok": True,
    }


def _resolve_htr_python_candidate(explicit_py: Optional[str] = None) -> str:
    candidates: List[str] = []
    if explicit_py:
        candidates.append(explicit_py)
    else:
        if platform.system().lower() == "windows":
            py_launcher = shutil.which("py")
            if py_launcher:
                for ver_flag in ("-3.12", "-3.11", "-3.10"):
                    try:
                        lp = subprocess.run(
                            [py_launcher, ver_flag, "-c", "import sys; print(sys.executable)"],
                            check=True,
                            capture_output=True,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                            timeout=10,
                        )
                        exe = lp.stdout.strip()
                        if exe:
                            candidates.append(exe)
                    except Exception:
                        continue
            for name in ("python3.12", "python3.11", "python3.10", "python"):
                found = shutil.which(name)
                if found:
                    candidates.append(found)
        else:
            for name in ("python3.12", "python3.11", "python3.10"):
                found = shutil.which(name)
                if found:
                    candidates.append(found)
        candidates.append(_resolve_real_python())

    seen = set()
    for cand in candidates:
        if not cand or cand in seen:
            continue
        seen.add(cand)
        try:
            proc = subprocess.run(
                [cand, "-c", "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')"],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
            parts = proc.stdout.strip().split(".")
            if len(parts) >= 2 and (int(parts[0]), int(parts[1])) >= (3, 10):
                return cand
        except Exception:
            continue

    raise RuntimeError(
        "--with-htr için Python 3.10+ (önerilen: Python 3.12) bulunamadı. "
        "Uygun bir yorumlayıcıyı --htr-python /yol/python3.12 ile belirtebilirsiniz."
    )


def _validate_htr_index_url(url: str) -> str:
    cleaned = (url or "").strip()
    if not cleaned or not cleaned.startswith("https://") or any(ch.isspace() for ch in cleaned):
        raise ValueError(f"Güvensiz veya geçersiz --htr-index-url değeri (yalnızca boşluksuz https:// URL kabul edilir): {url!r}")
    return cleaned


def _detect_nvidia_cuda_index_url() -> Optional[str]:
    """Windows/Linux'ta nvidia-smi üzerinden CUDA sürümünü algılayıp PyTorch wheel index URL'si döndürür."""
    if os.environ.get("OSMANLICA_HTR_NO_CUDA_AUTO", "").strip().lower() in ("1", "true", "yes"):
        return None
    sys_name = platform.system().lower()
    if sys_name not in ("windows", "linux"):
        return None
    smi_candidates: List[str] = []
    found = shutil.which("nvidia-smi")
    if found:
        smi_candidates.append(found)
    if sys_name == "windows":
        prog_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        sys_root = os.environ.get("SystemRoot", r"C:\Windows")
        for extra in (
            Path(prog_files) / "NVIDIA Corporation" / "NVSMI" / "nvidia-smi.exe",
            Path(sys_root) / "System32" / "nvidia-smi.exe",
        ):
            if extra.is_file():
                smi_candidates.append(str(extra))
    for smi in smi_candidates:
        try:
            proc = subprocess.run(
                [smi],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
            if proc.returncode != 0:
                continue
            m = re.search(r"CUDA Version:\s*(\d+)\.(\d+)", proc.stdout or "")
            if not m:
                continue
            ver = (int(m.group(1)), int(m.group(2)))
            if ver >= (12, 8):
                return "https://download.pytorch.org/whl/cu128"
            if ver >= (12, 6):
                return "https://download.pytorch.org/whl/cu126"
            if ver >= (12, 4):
                return "https://download.pytorch.org/whl/cu124"
            if ver >= (12, 1):
                return "https://download.pytorch.org/whl/cu121"
            if ver >= (11, 8):
                return "https://download.pytorch.org/whl/cu118"
            return None
        except Exception:
            continue
    return None


def _extract_torch_requirements(req_file: Path) -> List[str]:
    torch_pkgs = {"torch", "torchvision", "torchaudio"}
    out: List[str] = []
    for raw in req_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        pkg = re.split(r"[=<>~!;\[ ]", line, maxsplit=1)[0].strip().lower()
        if pkg in torch_pkgs:
            out.append(line)
    return out


def _install_htr_venv(
    install_home: Path,
    htr_python: Optional[str] = None,
    install_pip_deps: bool = True,
    pip_find_links: Optional[Path] = None,
    htr_index_url: Optional[str] = None,
) -> Dict[str, Any]:
    htr_venv_dir = install_home / ".venv_htr"
    req_file = install_home / "requirements-htr.txt"
    if not htr_venv_dir.is_dir() or not _venv_is_healthy(htr_venv_dir):
        if htr_venv_dir.exists():
            shutil.rmtree(htr_venv_dir)
        py_base = _resolve_htr_python_candidate(htr_python)
        print(f"[--with-htr] İzole .venv_htr oluşturuluyor ({py_base})...", file=sys.stderr, flush=True)
        venv_cmd = [py_base, "-m", "venv"]
        if platform.system().lower() != "windows":
            venv_cmd.append("--symlinks")
        venv_cmd.append(str(htr_venv_dir))
        subprocess.run(venv_cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if not _venv_is_healthy(htr_venv_dir):
            raise RuntimeError(
                f"İzole .venv_htr oluşturuldu ancak sağlıklı başlatılamadı: {htr_venv_dir}"
            )
    htr_py = _venv_python(htr_venv_dir)
    _configure_venv_pth(htr_py, install_home)
    effective_index_url: Optional[str] = None
    auto_detected_cuda = False
    if install_pip_deps:
        if not req_file.is_file():
            raise FileNotFoundError(f"HTR bağımlılık dosyası bulunamadı: {req_file}")
        if pip_find_links is None:
            if htr_index_url:
                effective_index_url = _validate_htr_index_url(htr_index_url)
            else:
                effective_index_url = _detect_nvidia_cuda_index_url()
                auto_detected_cuda = bool(effective_index_url)
        if effective_index_url:
            torch_reqs = _extract_torch_requirements(req_file)
            if torch_reqs:
                prefix = "NVIDIA CUDA tespit edildi; " if auto_detected_cuda else ""
                print(
                    f"[--with-htr] {prefix}PyTorch CUDA wheel kuruluyor ({effective_index_url})...",
                    file=sys.stderr,
                    flush=True,
                )
                torch_cmd = [
                    str(htr_py),
                    "-m",
                    "pip",
                    "install",
                    "--index-url",
                    effective_index_url,
                    *torch_reqs,
                ]
                try:
                    subprocess.run(torch_cmd, check=True, stdout=sys.stderr, stderr=sys.stderr)
                except subprocess.CalledProcessError as exc:
                    if not auto_detected_cuda:
                        raise
                    print(
                        f"[--with-htr] UYARI: CUDA wheel kurulumu başarısız oldu ({exc}); standart PyPI'dan devam ediliyor.",
                        file=sys.stderr,
                        flush=True,
                    )
                    effective_index_url = None
        print(f"[--with-htr] Bağımlılıklar kuruluyor ({req_file.name})...", file=sys.stderr, flush=True)
        pip_cmd = [str(htr_py), "-m", "pip", "install", "-r", str(req_file)]
        if pip_find_links is not None:
            pip_cmd.extend(["--no-index", "--find-links", str(pip_find_links)])
        subprocess.run(pip_cmd, check=True, stdout=sys.stderr, stderr=sys.stderr)
        print("[--with-htr] torch ve transformers doğrulanıyor...", file=sys.stderr, flush=True)
        subprocess.run(
            [str(htr_py), "-c", "import torch, transformers"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        print("[--with-htr] .venv_htr kurulumu tamamlandı.", file=sys.stderr, flush=True)
    return {
        "enabled": True,
        "venv_dir": str(htr_venv_dir),
        "python_bin": str(htr_py),
        "pip_installed": bool(install_pip_deps),
        "requirements": str(req_file),
        "cuda_index_url": effective_index_url,
        "cuda_auto_detected": auto_detected_cuda,
    }


def _snapshot(path: Path):
    """Content inventory, without traversing links into other installations."""
    if path.is_symlink():
        return ("link", os.readlink(path))
    if path.is_dir():
        return {p.name: _snapshot(p) for p in path.iterdir()}
    if path.is_file():
        return ("file", _sha256_file(path))
    if path.exists():
        raise ValueError(f"Unsupported file type: {path}")
    return None


class _StagedInstall:
    """Build on verified clones. Keep the originals until every swap succeeds."""
    def __init__(self, *targets):
        self.targets = list(targets)
        self.roots = []
        self.before = {}
        self.staged = {}
        self.keep = False

    def cleanup(self):
        if not self.keep:
            for root in self.roots:
                shutil.rmtree(root, ignore_errors=True)

    def prepare(self):
        if len({p.resolve() for p in self.targets}) != len(self.targets):
            raise ValueError("Duplicate installation targets")
        for dest in self.targets:
            if (dest.is_symlink() or _is_filesystem_root(dest) or
                    any(other.resolve() in dest.resolve().parents for other in self.targets)):
                raise ValueError(f"Invalid or nested target: {dest}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            root = Path(tempfile.mkdtemp(prefix=".osm-", dir=str(dest.parent)))
            self.roots.append(root)
            clone = root / dest.name
            self.before[dest] = _snapshot(dest)
            if dest.is_dir():
                shutil.copytree(dest, clone, symlinks=True)
            elif dest.is_file():
                shutil.copy2(dest, clone)
            if _snapshot(clone) != self.before[dest]:
                raise RuntimeError(f"Backup verification failed: {dest}")
            self.staged[dest] = clone
        return tuple(self.staged.values())

    def publish(self):
        # Check for concurrent changes before moving any original.
        for dest in self.targets:
            if self.before[dest] != _snapshot(dest):
                raise RuntimeError(f"Changed during installation: {dest}")
        moved = []
        try:
            for dest, clone in self.staged.items():
                old = clone.parent / ("old-" + dest.name)
                if dest.exists():
                    dest.replace(old)
                moved.append((dest, clone, old))
                clone.replace(dest)
        except BaseException as exc:
            failures = []
            for dest, clone, old in reversed(moved):
                try:
                    if dest.exists():
                        dest.replace(clone)
                    if old.exists():
                        old.replace(dest)
                except OSError as error:
                    failures.append(str(error))
            if failures:
                self.keep = True
                raise RuntimeError(f"Restore failed: {failures}. Recovery folders: {self.roots}") from exc
            raise


def _doctor(home: Path, skill: Path, config: Path, client: str):
    db = home / "data" / "osmanlica_public_kb.db"
    marker = _read_managed_marker(home) or {}
    expected = _load_release_manifest().get("db_sha256")
    checks = {"runtime": (home / "osmanlica_mcp_server.py").is_file(),
              "skill": (skill / "SKILL.md").is_file(),
              "client": client in marker.get("installed_clients", {}),
              "db_sha256": bool(expected and db.is_file() and _sha256_file(db) == expected)}
    try:
        raw = config.read_text(encoding="utf-8")
        entries = (_parse_and_validate_toml(raw, allow_bootstrap=False).get("mcp_servers", {})
                   if client == "codex" else json.loads(raw).get("mcpServers", {}))
        entry = entries[MCP_SERVER_NAME]
        checks["config"] = (entry["args"] == [str(home / "osmanlica_mcp_server.py")]
                            and Path(entry["command"]).is_file()
                            and entry["env"].get("OSMANLICA_PUBLIC_ONLY") == "1")
    except (ValueError, KeyError, TypeError, AttributeError, RuntimeError, OSError, ImportError):
        checks["config"] = False
    return {"client": client, "status": "OK" if all(checks.values()) else "CHECK",
            "version": marker.get("version"), "checks": checks,
            "optional_python": {name: _venv_python(home / name).is_file()
                                for name in (".venv_htr", ".venv_kraken_yolo")}}


def install_or_update(
    install_home: Path,
    skill_dir: Path,
    mcp_config_path: Path,
    client: str = "antigravity",
    db_source: Optional[Path] = None,
    db_url: Optional[str] = None,
    release_base_url: Optional[str] = None,
    expected_sha256: Optional[str] = None,
    expected_db_sha256: Optional[str] = None,
    create_venv: bool = True,
    install_pip_deps: bool = True,
    pip_find_links: Optional[Path] = None,
    with_htr: bool = False,
    htr_python: Optional[str] = None,
    htr_index_url: Optional[str] = None,
    force: bool = False,
) -> Dict[str, Any]:
    if sys.version_info < (3, 9):
        raise RuntimeError(f"Python 3.9+ gerekli, mevcut: {sys.version}")

    # 0. Mevcut özel kurulumu koru ve kaynak manifestini doğrula
    _guard_existing_private_installation(
        install_home, skill_dir, mcp_config_path, client=client, force=force, pip_find_links=pip_find_links
    )
    manifest_info = _verify_source_manifest()

    live, live_skill, live_config = (p.absolute() for p in (install_home, skill_dir, mcp_config_path))
    txn = _StagedInstall(live, live_skill, live_config)
    try:
        install_home, skill_dir, mcp_config_path = txn.prepare()
        for item in ("data", "skills", ".venv", ".venv_htr", "work", MANAGED_MARKER_FILENAME):
            if (install_home / item).is_symlink():
                raise ValueError(f"Cannot stage linked installation component: {item}")
        (install_home / "work").mkdir(parents=True, exist_ok=True)
        # 1. Çekirdek ve skill dosyalarını kopyala
        install_home.mkdir(parents=True, exist_ok=True)
        for rel in (
            "VERSION",
            "LICENSE",
            "LICENSE_NOTICES.md",
            "requirements-htr.txt",
            "requirements.txt",
            "db_release_manifest.json",
            "osmanlica_core.py",
            "osmanlica_sorgula.py",
            "osmanlica_mcp_server.py",
        ):
            src = REPO_ROOT / rel
            if src.is_file():
                if (install_home / rel).is_symlink():
                    raise ValueError(rel)
                shutil.copy2(src, install_home / rel)

        src_skill = REPO_ROOT / "skills" / "osmanlica-uzmani"
        if not src_skill.is_dir():
            raise FileNotFoundError(f"Skill klasörü bulunamadı: {src_skill}")

        for dst_s in (install_home / "skills" / "osmanlica-uzmani", skill_dir):
            if dst_s.exists():
                shutil.rmtree(dst_s)
            dst_s.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src_skill, dst_s)

        # 2. İzole .venv oluştur ve bağımlılıkları kur (sistem Python'ına dokunma!)
        venv_dir = install_home / ".venv"
        if create_venv:
            if not venv_dir.is_dir() or not _venv_is_healthy(venv_dir):
                if venv_dir.exists():
                    shutil.rmtree(venv_dir)
                real_py = _resolve_real_python()
                venv_cmd = [real_py, "-m", "venv"]
                if platform.system().lower() != "windows":
                    venv_cmd.append("--symlinks")
                venv_cmd.append(str(venv_dir))
                subprocess.run(venv_cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
                if not _venv_is_healthy(venv_dir):
                    raise RuntimeError(
                        f"İzole .venv oluşturuldu ancak sağlıklı başlatılamadı (encodings kontrolü başarısız): {venv_dir}"
                    )
            py_bin = _venv_python(venv_dir)
            _configure_venv_pth(py_bin, install_home)
            if install_pip_deps:
                req_file = install_home / "requirements.txt"
                pip_cmd = [str(py_bin), "-m", "pip", "install", "--quiet"]
                if pip_find_links is not None:
                    pip_cmd.extend(["--no-index", "--find-links", str(pip_find_links)])
                if req_file.is_file():
                    pip_cmd.extend(["-r", str(req_file)])
                else:
                    pip_cmd.extend(["pillow", "numpy", "opencv-python-headless", "pymupdf"])
                subprocess.run(pip_cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
        else:
            py_bin = Path(sys.executable)

        # 2b. İsteğe bağlı izole .venv_htr (Azra HTR + Helsinki sinirsel LM) kurulumu
        htr_info: Optional[Dict[str, Any]] = None
        if with_htr:
            htr_info = _install_htr_venv(
                install_home,
                htr_python=htr_python,
                install_pip_deps=install_pip_deps,
                pip_find_links=pip_find_links,
                htr_index_url=htr_index_url,
            )

        # 3. Veritabanını kur ve SHA-256 + quick_check + public politika doğrula
        db_path, actual_db_sha = _install_database(
            install_home,
            db_source=db_source,
            db_url=db_url,
            release_base_url=release_base_url,
            expected_gz_sha256=expected_sha256,
            expected_db_sha256=expected_db_sha256,
            require_sha256=True,
        )

        # 4. Sahiplik işaretçilerini yaz (kurulu skill CLI betikleri ve çoklu istemci referans sayımı için)
        _write_managed_marker(
            install_home,
            install_home,
            db_path,
            actual_db_sha,
            client,
            skill_dir=skill_dir,
            mcp_config_path=mcp_config_path,
        )
        _write_managed_marker(
            skill_dir,
            install_home,
            db_path,
            actual_db_sha,
            client,
            skill_dir=skill_dir,
            mcp_config_path=mcp_config_path,
        )

        smoke = _run_smoke_test(py_bin, install_home, skill_dir, check_imaging_deps=(create_venv and install_pip_deps))
        if not smoke.get("ok") or smoke.get("tools_count") != 17:
            raise RuntimeError("MCP verification failed")

        # Config and markers must point to final paths, never the temporary clone.
        for directory in (install_home, skill_dir):
            marker = _read_managed_marker(directory)
            # Match the canonical paths checked before uninstall, including
            # Windows short names and macOS /tmp aliases.
            marker.update(install_home=str(live.resolve()),
                          db_path=str(live.resolve() / "data" / db_path.name))
            if directory == install_home:
                marker["installed_clients"][client] = dict(
                    skill_dir=str(live_skill.resolve()), mcp_config=str(live_config.resolve()))
            (directory / MANAGED_MARKER_FILENAME).write_text(
                json.dumps(marker, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if create_venv:
            _configure_venv_pth(py_bin, live)
            py_bin = _venv_python(live / ".venv")
        if htr_info:
            _configure_venv_pth(_venv_python(install_home / ".venv_htr"), live)
            for key in ("venv_dir", "python_bin", "requirements"):
                htr_info[key] = str(live / Path(htr_info[key]).relative_to(install_home))

        args = (mcp_config_path, py_bin, live / "osmanlica_mcp_server.py", live)
        if client == "codex":
            _update_codex_toml_config(*args, force=force, pip_find_links=pip_find_links)
        elif client == "gemini":
            _update_gemini_mcp_config(*args, force=force)
        else:
            _update_json_mcp_config(*args)
        # New POSIX console scripts and activation helpers embed the staging prefix.
        for venv in (".venv", ".venv_htr"):
            directory = install_home / venv / ("Scripts" if os.name == "nt" else "bin")
            if not directory.is_dir():
                continue
            for helper in directory.iterdir():
                if helper.is_symlink() or not helper.is_file() or helper.stat().st_size > 1048576:
                    continue
                raw = helper.read_bytes()
                if b"\x00" not in raw and os.fsencode(install_home) in raw:
                    helper.write_bytes(raw.replace(os.fsencode(install_home), os.fsencode(live)))
        txn.publish()
        install_home, skill_dir, mcp_config_path = live, live_skill, live_config
        db_path = live / "data" / db_path.name
        return {
            "status": "OK",
            "version": _read_version(),
            "client": client,
            "platform": f"{platform.system()} {platform.machine()}",
            "install_home": str(install_home),
            "skill_dir": str(skill_dir),
            "mcp_config": str(mcp_config_path),
            "python_bin": str(py_bin),
            "htr_venv": htr_info,
            "db_path": str(db_path),
            "db_sha256": actual_db_sha,
            "source_manifest": manifest_info,
            "smoke_test": smoke,
        }
    finally:
        txn.cleanup()


def _guard_gemini_uninstall(install_home: Path, skill_dir: Path, mcp_config_path: Path) -> None:
    # Preflight before any deletion. Never remove an unmanaged sibling client or
    # runtime when the Gemini CLI installation was not recorded.
    data = _read_gemini_config(mcp_config_path)
    servers = data.get("mcpServers", {})
    if MCP_SERVER_NAME in servers and not _is_managed_gemini_entry(servers[MCP_SERVER_NAME], install_home):
        raise PermissionError(f"Yönetilmeyen Gemini CLI MCP kaydı korunuyor: {mcp_config_path}")
    marker = _read_managed_marker(install_home)
    if install_home.exists():
        if not marker:
            raise PermissionError(f"Yönetilmeyen kurulum dizini silinmedi: {install_home}")
        if "gemini" not in (marker.get("installed_clients") or {}):
            raise PermissionError(f"Bu ortak çalışma ortamında yönetilen Gemini CLI kurulumu bulunamadı: {install_home}")
    if skill_dir.exists():
        skill_marker = _read_managed_marker(skill_dir) or {}
        if skill_marker.get("client") != "gemini" or skill_marker.get("install_home") != str(install_home.resolve()):
            raise PermissionError(f"Yönetilmeyen Gemini CLI skill dizini silinmedi: {skill_dir}")


def uninstall(
    install_home: Path,
    skill_dir: Path,
    mcp_config_path: Path,
    client: str = "antigravity",
    force: bool = False,
) -> Dict[str, Any]:
    removed_home = False
    removed_skill = False
    remaining_clients: List[str] = []

    if client == "gemini":
        _guard_gemini_uninstall(install_home, skill_dir, mcp_config_path)

    # Complete ownership checks before removing either the skill or MCP entry.
    if install_home.exists() and _read_managed_marker(install_home) is None and not force:
        raise PermissionError(f"Yönetilmeyen kurulum dizini silinmedi: {install_home}")
    if skill_dir.exists() and not (_is_managed_dir(skill_dir) or force):
        raise PermissionError(f"Yönetilmeyen skill dizini silinmedi: {skill_dir}")

    if skill_dir.exists():
        if _is_managed_dir(skill_dir) or force:
            shutil.rmtree(skill_dir)
            removed_skill = True
        else:
            raise PermissionError(f"Yönetilmeyen skill dizini silinmedi: {skill_dir}")

    removed_mcp = _remove_from_mcp_config(mcp_config_path, client=client, install_home=install_home)

    if install_home.exists():
        marker = _read_managed_marker(install_home)
        if marker is None and not force:
            raise PermissionError(f"Yönetilmeyen kurulum dizini silinmedi: {install_home}")
        installed_clients = dict((marker or {}).get("installed_clients") or {})
        installed_clients.pop(client, None)
        remaining_clients = sorted(installed_clients.keys())
        if remaining_clients and (not force or client == "gemini"):
            # Başka aktif yönetilen istemciler hâlâ ortak veritabanı ve .venv kullanıyor -> KORU!
            marker["installed_clients"] = installed_clients
            (install_home / MANAGED_MARKER_FILENAME).write_text(
                json.dumps(marker, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            removed_home = False
        else:
            shutil.rmtree(install_home)
            removed_home = True

    return {
        "status": "UNINSTALLED",
        "client": client,
        "removed_install_home": removed_home,
        "removed_skill_dir": removed_skill,
        "removed_mcp_entry": removed_mcp,
        "remaining_clients": remaining_clients,
    }


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = argparse.ArgumentParser(description=f"Osmanlıca Uzmanı tek komutlu kurulum, güncelleme ve kaldırma (v{_read_version()})")
    parser.add_argument("--client", choices=("antigravity", "codex", "chatgpt", "claude", "gemini", "all"), default="antigravity",
                        help="chatgpt: masaüstü ChatGPT/Codex ortak yapılandırması; gemini: Gemini CLI (masaüstü uygulaması için elle bağlantı)")
    parser.add_argument("--doctor", action="store_true", help="Salt okunur kurulum tanısı")
    parser.add_argument("--update", action="store_true", help="Mevcut kurulumu güncelle")
    parser.add_argument("--uninstall", action="store_true", help="Mevcut yönetilen kurulumu kaldır")
    parser.add_argument("--install-home", type=Path, default=_default_install_home())
    parser.add_argument("--skill-dir", type=Path, default=None)
    parser.add_argument("--mcp-config", type=Path, default=None)
    parser.add_argument("--db-source", type=Path, default=None, help="Yerel çevrimdışı .db veya .db.gz dosyası")
    parser.add_argument("--db-url", type=str, default=None, help="Özel .db.gz indirme URL'si")
    parser.add_argument("--release-base-url", type=str, default=None, help="Release taban URL'si")
    parser.add_argument("--expected-sha256", type=str, default=None, help="Beklenen .db.gz SHA-256")
    parser.add_argument("--expected-db-sha256", type=str, default=None, help="Beklenen açılmış .db SHA-256")
    parser.add_argument("--no-venv", action="store_true", help="İzole .venv oluşturma")
    parser.add_argument("--skip-pip", action="store_true", help="Görüntü/PDF pip bağımlılıklarını atla")
    parser.add_argument("--pip-find-links", type=Path, default=None, help="Yerel wheel dizini (çevrimdışı pip)")
    parser.add_argument(
        "--profile",
        choices=("core", "academic-nlp", "local-htr"),
        default="core",
        help="Kurulum profili: core (MIT, hafif), academic-nlp (ticari olmayan Helsinki MLM/NER/Translit), local-htr (yerel Azra/CHURRO/Kraken/YOLO).",
    )
    parser.add_argument(
        "--with-htr",
        action="store_true",
        help="İsteğe bağlı izole .venv_htr (Azra HTR + Helsinki sinirsel LM) ortamını kur (Python 3.10+)",
    )
    parser.add_argument(
        "--htr-python",
        type=str,
        default=None,
        help="--with-htr için özel Python 3.10+ yorumlayıcı yolu",
    )
    parser.add_argument(
        "--htr-index-url",
        type=str,
        default=None,
        help="--with-htr pip kurulumu için ek indeks URL'si (ör. CUDA: https://download.pytorch.org/whl/cu124)",
    )
    parser.add_argument("--force", action="store_true", help="Mevcut özel kurulumun üzerine yazmaya zorla")
    args = parser.parse_args()

    effective_with_htr = bool(args.with_htr or args.profile in ("academic-nlp", "local-htr"))
    if args.profile == "academic-nlp":
        print(
            "[BİLGİ] academic-nlp profili: Helsinki modelleri (ota-roberta-base, ota-mdeberta-v3-base-ner, "
            "Ota-Translit-Qwen3.5-4B) yalnızca ticari olmayan akademik kullanım lisansına tabidir.",
            file=sys.stderr,
        )
    elif args.profile == "local-htr":
        print(
            "[BİLGİ] local-htr profili: Azra-1-Mini, Stanford CHURRO-3B, Kraken ve YOLO satır ağırlıkları "
            "kendi lisanslarına tabidir ve depo dışında yerel önbellekten yüklenir.",
            file=sys.stderr,
        )

    # Desktop ChatGPT and Codex share one configuration and ownership marker.
    # Normalize before install/update/uninstall so aliases cannot orphan an installation.
    selected_client = "codex" if args.client == "chatgpt" else args.client
    clients: List[str] = ["antigravity", "codex", "claude", "gemini"] if selected_client == "all" else [selected_client]
    if args.doctor:
        reports = [_doctor(args.install_home.absolute(),
                           (args.skill_dir or _default_skills_dir(c)).absolute(),
                           (args.mcp_config or _default_mcp_config(c)).absolute(), c) for c in clients]
        print(json.dumps(reports, ensure_ascii=False, indent=2))
        return 0 if all(r["status"] == "OK" for r in reports) else 1
    if selected_client == "all":
        if args.uninstall:
            # Earlier versions did not manage Gemini CLI. Leave any independently
            # configured Gemini skill or settings alone.
            managed_clients = (_read_managed_marker(args.install_home) or {}).get("installed_clients") or {}
            if "gemini" not in managed_clients:
                clients.remove("gemini")
            else:
                _guard_gemini_uninstall(args.install_home, _default_skills_dir("gemini"), _default_mcp_config("gemini"))
        else:
            # Check all targets before modifying any existing installation.
            for cl in clients:
                _guard_existing_private_installation(
                    args.install_home, _default_skills_dir(cl), _default_mcp_config(cl),
                    client=cl, force=args.force, pip_find_links=args.pip_find_links,
                )
    results = []
    for cl in clients:
        s_dir = args.skill_dir if (args.skill_dir and len(clients) == 1) else _default_skills_dir(cl)
        m_cfg = args.mcp_config if (args.mcp_config and len(clients) == 1) else _default_mcp_config(cl)
        if args.uninstall:
            res = uninstall(args.install_home, s_dir, m_cfg, client=cl, force=args.force)
        else:
            res = install_or_update(
                install_home=args.install_home,
                skill_dir=s_dir,
                mcp_config_path=m_cfg,
                client=cl,
                db_source=args.db_source,
                db_url=args.db_url,
                release_base_url=args.release_base_url,
                expected_sha256=args.expected_sha256,
                expected_db_sha256=args.expected_db_sha256,
                create_venv=not args.no_venv,
                install_pip_deps=not args.skip_pip,
                pip_find_links=args.pip_find_links,
                with_htr=effective_with_htr,
                htr_python=args.htr_python,
                htr_index_url=args.htr_index_url,
                force=args.force,
            )
        results.append(res)

    print(json.dumps(results[0] if len(results) == 1 else {"clients": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
