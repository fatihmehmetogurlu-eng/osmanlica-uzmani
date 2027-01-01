import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'skills/osmanlica-uzmani/scripts'))
import osmanlica_mcp_server as server
import osmanlica_sorgula as query
import takvim_cevir
import kurulum


def test_archive_write_requires_explicit_separate_database(tmp_path):
    kb = tmp_path / 'public.db'
    archive = tmp_path / 'archive.db'
    for db in (kb, archive):
        with sqlite3.connect(db) as c:
            c.execute('CREATE TABLE dogrulanmis_okumalar (id INTEGER PRIMARY KEY, baslik TEXT, belge_turu TEXT, hat_turu TEXT, tarih_hicri_rumi TEXT, osmanlica_metin TEXT, transkripsiyon TEXT, gunumuz_turkcesi TEXT, notlar TEXT, rasm_iskelet TEXT)')
    source = tmp_path / 'reading.json'
    source.write_text(json.dumps({'baslik': 'test'}), encoding='utf-8')
    env = dict(os.environ, OSMANLICA_DB_PATH=str(kb))
    def run(*args):
        return subprocess.run([sys.executable, str(ROOT / 'osmanlica_sorgula.py'), *map(str, args)], env=env, capture_output=True, text=True)
    assert run('--okuma-ekle', source).returncode != 0
    assert run('--okuma-ekle', source, '--arsiv-db', kb).returncode != 0
    result = run('--okuma-ekle', source, '--arsiv-db', archive)
    assert result.returncode == 0, result.stderr
    with sqlite3.connect(kb) as c:
        assert c.execute('SELECT count(*) FROM dogrulanmis_okumalar').fetchone()[0] == 0
    with sqlite3.connect(archive) as c:
        assert c.execute('SELECT baslik FROM dogrulanmis_okumalar').fetchone()[0] == 'test'


def test_fts_special_characters_are_literal(capsys):
    c = sqlite3.connect(':memory:')
    c.execute('CREATE VIRTUAL TABLE kitap_sayfalari_fts USING fts5(a, b)')
    c.execute('CREATE TABLE kitap_sayfalari (id INTEGER, kitap_adi TEXT, dosya_adi TEXT, sayfa_no INTEGER)')
    c.execute('CREATE VIRTUAL TABLE youtube_dersleri_fts USING fts5(a, b, c, d, e)')
    c.execute('CREATE TABLE youtube_dersleri (id INTEGER, video_id TEXT, kanal TEXT, oynatma_listesi TEXT, baslik TEXT)')
    for word in ('"', '"quoted"', '*', '  '):
        query.query_books(c, word)
        query.query_videos(c, word)


def test_date_input_does_not_fabricate_day():
    assert takvim_cevir.parse_date_string('287-03-12', 'hicri') == (1287, 3, 12)
    assert takvim_cevir.parse_date_string('12-03-287', 'rumi') == (1287, 3, 12)
    assert takvim_cevir.parse_date_string('287-03-12', 'miladi') == (287, 3, 12)
    with pytest.raises(ValueError):
        takvim_cevir.parse_date_string('Şevval 1287', 'hicri')
    with pytest.raises(ValueError):
        takvim_cevir.parse_date_string('evail Şevval 1287', 'hicri')


def test_mcp_error_and_miladi():
    response = server._handle_request({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'takvim_cevir', 'arguments': {}}})
    assert response['result']['isError'] is True
    response = server._handle_request({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {'name': 'takvim_cevir', 'arguments': {'miladi': '1909-04-03'}}})
    assert response['result']['isError'] is False
    assert json.loads(response['result']['content'][0]['text'])['miladi_donusum']['miladi']['iso'] == '1909-04-03'


def test_uninstall_checks_home_before_removing_skill_or_config(tmp_path):
    home, skill, config = tmp_path/'home', tmp_path/'skill', tmp_path/'config.json'
    home.mkdir()
    skill.mkdir()
    (skill / kurulum.MANAGED_MARKER_FILENAME).write_text('{}', encoding='utf-8')
    config.write_text('{"mcpServers": {"osmanlica-uzmani": {"command": "example"}}}', encoding='utf-8')
    before = config.read_bytes()
    with pytest.raises(PermissionError):
        kurulum.uninstall(home, skill, config)
    assert skill.is_dir()
    assert config.read_bytes() == before


def test_missing_siyakat_assets_are_reported():
    import siyakat
    with pytest.raises(FileNotFoundError, match='kataloğu'):
        siyakat.isaret_katalogu_yukle()
    assert siyakat.yaz(125)['gorseller'] == []
    assert siyakat._test() == 2


def test_private_files_are_ignored():
    paths = ['feedback.db', 'osmanlica_kb.db-wal', 'nested/work/page.png', 'crops/document.png']
    result = subprocess.run(['git', 'check-ignore', '--no-index', *paths], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0
    assert set(result.stdout.splitlines()) == set(paths)
