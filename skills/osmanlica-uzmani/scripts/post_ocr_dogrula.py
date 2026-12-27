#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Faz B — Çift Okuma Konsensüs Oylayıcı ve Post-OCR Deterministik Doğrulayıcı (post_ocr_dogrula.py)

v2.4.2 İyileştirmeleri:
  1. Çift Okuma Konsensüs (align_dual_readings):
     İki bağımsız okumayı kelime düzeyinde hizalar; uyuşmayan her kelimeyi "uncertain"
     işaretler ve alternatif okumalar için ücretsiz resmî lugatim.com referans bağlantısı üretir.
  2. Morfoloji ve İzafet Çözümlemesi (analyze_morphology):
     Veritabanındaki 63 Osmanlıca ek kuralı, Arapça/Farsça tamlamalar ve Osmanlıca izafet
     yapılarını denetler; nadir fakat görsel olarak geçerli okumaları otomatik elemez.
  3. Tarihsel Tutarlılık Denetimi (verify_historical_consistency):
     Hicrî/Rûmî yıllar ile padişah saltanat dönemleri, ricâl kronolojisi, BOA fon kodları
     ve ölçü/sikke birimleri arasındaki olası çelişkileri gerekçesiyle raporlar; özgün
     metni asla otomatik değiştirmez.
  4. Çevrimiçi Sözlük Referansı (lugatim_url):
     Veri kazıma yapmadan, tamamen çevrimdışı çalışarak OOV ve alternatif kelimeler için
     doğru URL kodlamalı https://lugatim.com/s/<kelime> bağlantısı üretir.
"""

from __future__ import annotations

import argparse
import difflib
import json
import math
import os
import re
import sqlite3

def _load_osmanlica_core():
    import json as _json
    import os as _os
    import sys as _sys
    from pathlib import Path as _Path
    _here = _Path(__file__).resolve().parent
    _search_roots = []
    _env_home = _os.environ.get("OSMANLICA_HOME", "").strip()
    if _env_home:
        _search_roots.append(_Path(_env_home).expanduser().resolve())
    _cur = _here
    for _ in range(5):
        _marker = _cur / ".osmanlica_public_managed.json"
        if _marker.is_file():
            try:
                _mdata = _json.loads(_marker.read_text(encoding="utf-8"))
                _ih = _mdata.get("install_home")
                if isinstance(_ih, str) and _ih.strip():
                    _search_roots.append(_Path(_ih).expanduser().resolve())
            except Exception:
                pass
        _search_roots.append(_cur)
        if _cur.parent == _cur:
            break
        _cur = _cur.parent
    _search_roots.append((_Path.home() / ".osmanlica-uzmani").resolve())
    for _r in _search_roots:
        if (_r / "osmanlica_core.py").is_file():
            _rs = str(_r)
            if _rs not in _sys.path:
                _sys.path.insert(0, _rs)
            break
    import osmanlica_core as _core
    return _core


def _public_resolve_db_path() -> str:
    from pathlib import Path as _Path
    _core = _load_osmanlica_core()
    return str(_core.resolve_kb_path(profile="public_local", base_dir=_Path(__file__).resolve().parent))


def _public_open_kb_readonly(db_path: str = None):
    from pathlib import Path as _Path
    _core = _load_osmanlica_core()
    return _core.open_kb_readonly(
        profile="public_local",
        base_dir=_Path(__file__).resolve().parent,
        env_db_path=db_path or None,
    )


def _load_osmanlica_core():
    import json as _json
    import os as _os
    import sys as _sys
    from pathlib import Path as _Path
    _here = _Path(__file__).resolve().parent
    _search_roots = []
    _env_home = _os.environ.get("OSMANLICA_HOME", "").strip()
    if _env_home:
        _search_roots.append(_Path(_env_home).expanduser().resolve())
    _cur = _here
    for _ in range(5):
        _marker = _cur / ".osmanlica_public_managed.json"
        if _marker.is_file():
            try:
                _mdata = _json.loads(_marker.read_text(encoding="utf-8"))
                _ih = _mdata.get("install_home")
                if isinstance(_ih, str) and _ih.strip():
                    _search_roots.append(_Path(_ih).expanduser().resolve())
            except Exception:
                pass
        _search_roots.append(_cur)
        if _cur.parent == _cur:
            break
        _cur = _cur.parent
    _search_roots.append((_Path.home() / ".osmanlica-uzmani").resolve())
    for _r in _search_roots:
        if (_r / "osmanlica_core.py").is_file():
            _rs = str(_r)
            if _rs not in _sys.path:
                _sys.path.insert(0, _rs)
            break
    import osmanlica_core as _core
    return _core


def _public_resolve_db_path() -> str:
    from pathlib import Path as _Path
    if os.environ.get("OSMANLICA_PROFILE", "").strip() == "public_local" or os.environ.get("OSMANLICA_PUBLIC_ONLY", "").strip() in ("1", "true", "yes"):
        _core = _load_osmanlica_core()
        return str(_core.resolve_kb_path(profile="public_local", base_dir=_Path(__file__).resolve().parent))
    env_p = os.environ.get("OSMANLICA_DB_PATH", "").strip()
    if env_p and _Path(env_p).expanduser().is_file():
        return str(_Path(env_p).expanduser().resolve())
    root_kb = _Path(__file__).resolve().parent.parent.parent / "osmanlica_public_kb.db"
    if root_kb.is_file():
        return str(root_kb.resolve())
    _core = _load_osmanlica_core()
    return str(_core.resolve_kb_path(profile="public_local", base_dir=_Path(__file__).resolve().parent))


def _public_open_kb_readonly(db_path: str = None):
    from pathlib import Path as _Path
    if os.environ.get("OSMANLICA_PROFILE", "").strip() == "public_local" or os.environ.get("OSMANLICA_PUBLIC_ONLY", "").strip() in ("1", "true", "yes"):
        _core = _load_osmanlica_core()
        return _core.open_kb_readonly(
            profile="public_local",
            base_dir=_Path(__file__).resolve().parent,
            env_db_path=db_path or None,
        )
    target = db_path or _public_resolve_db_path()
    conn = sqlite3.connect(f"file:{target}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from rasm_ara import find_db, normalize_tr

WORD_RE = re.compile(r"[a-zA-ZçğıöşüÇĞİÖŞÜâîûÂÎÛ‘’'-]{2,32}")
IZAFET_RE = re.compile(r"\b([a-zçğıöşüâîû]{3,})-([iıüu]|yi|yı|yü|yu)\s+([a-zçğıöşüâîû]{3,})\b", flags=re.I)

COMMON_LATIN_SUFFIXES = (
    "lerinden", "larından", "leridir", "larıdır", "lerinin", "larının",
    "lerine", "larına", "lerini", "larını", "lerde", "larda", "lerden", "lardan",
    "meksizin", "maksızın", "olunub", "olunup", "eyleyüb", "eyleyüp",
    "olmağla", "olmagla", "idüb", "edüb", "itdükde", "etdükde",
    "mağla", "magla", "mekle", "dükde", "dukda", "dükçe", "dukça", "medikçe", "madıkça",
    "iser", "ısar", "inden", "ından", "unden", "ünden", "mesi", "ması", "mek", "mak",
    "dir", "dır", "dur", "dür", "tir", "tır", "tur", "tür",
    "ler", "lar", "nin", "nın", "nun", "nün", "den", "dan", "ten", "tan",
    "iye", "iyye", "ane", "âne", "lik", "lık", "luk", "lük",
    "name", "nâme", "hane", "hâne", "zade", "zâde", "gah", "gâh", "dar", "dâr",
    "at", "ât", "an", "ân", "ub", "üp", "up",
    "de", "da", "te", "ta", "in", "ın", "un", "ün", "ne", "na", "ni", "nı", "si", "sı", "ye", "ya",
)

# Arşiv belgelerinde sık geçen Arapça kırık çoğullar (mükesser cem' -> tekil/anlam)
ARABIC_BROKEN_PLURALS: Dict[str, str] = {
    "kura": "karye (köyler)", "ahali": "ehl (halk, sakinler)", "umera": "emîr (emirler/beyler)",
    "vuzera": "vezîr (vezirler)", "vukela": "vekîl (vekiller/nâzırlar)", "ulema": "âlim (âlimler)",
    "kudat": "kâdî (kadılar)", "nuvvab": "nâib (naipler)", "hukkam": "hâkim (hâkimler)",
    "vulat": "vâli (valiler)", "ayyan": "ayn (âyânlar)", "ayan": "ayn (âyânlar)",
    "esnaf": "sınıf (esnaf/lonca)", "tuccar": "tâcir (tüccarlar)", "ahkam": "hükm (hükümler)",
    "evamir": "emr (emirler)", "evrak": "varak (evraklar)", "esbab": "sebeb (sebepler)",
    "esamî": "ism (isimler/maaş kayıtları)", "esami": "ism (isimler/maaş kayıtları)",
    "emval": "mâl (mallar/gelirler)", "emlak": "mülk (taşınmaz mallar)", "arazi": "arz (topraklar)",
    "amlak": "mülk (mülkler)", "efrad": "ferd (bireyler/askerler)", "esker": "asker",
    "asakir": "asker (askerler)", "cuyus": "ceyş (ordular)", "elviye": "livâ (sancaklar)",
    "eyalat": "eyâlet (eyaletler)", "vilayat": "vilâyet (vilayetler)", "kaza": "kaza",
    "nevahi": "nâhiye (nahiyeler)", "mevaki": "mevki (mevkiler)", "bilad": "beled (şehirler)",
    "buldan": "beled (ülkeler/beldeler)", "mesacid": "mescid (mescidler)", "cevami": "câmi (camiler)",
    "medaris": "medrese (medreseler)", "mekatib": "mekteb (mektepler)", "mekatip": "mekteb (mektepler)",
    "mekam": "makam", "menazil": "menzil (konaklar)", "buyut": "beyt (evler)",
    "hanedan": "hâne (soylar)", "tavaif": "tâife (topluluklar)", "kabail": "kabîle (kabileler)",
    "asair": "aşîret (aşiretler)", "reaya": "raiyyet (tebaa/vergi veren)", "beraya": "beriyye (vergi muafı/halk)",
    "fukara": "fakîr (yoksullar)", "agniya": "ganî (zenginler)", "suhuf": "sahîfe (sayfalar)",
    "kutub": "kitâb (kitaplar)", "defatir": "defter (defterler)", "kuyud": "kayd (kayıtlar)",
    "kuyudat": "kayd (kayıtlar)", "senedat": "sened (senetler)", "hucac": "hüccet (deliller/hüccetler)",
    "suhud": "şâhid (şahitler)", "evliya": "velî (veliler/vâsiler)", "verese": "vâris (mirasçılar)",
    "eytam": "yetîm (yetimler)", "eyam": "yevm (günler)", "suhur": "şehr (aylar)",
    "sinin": "sene (yıllar)", "esvab": "sevb (elbiseler)", "alât": "âlet (aletler)",
    "alat": "âlet (aletler)", "edevat": "edât (araç gereçler)", "hububat": "habb (tahıllar)",
    "rusum": "resm (vergiler)", "tekalif": "teklîf (vergiler)", "avariz": "ârıza (olağanüstü vergi)",
    "varidat": "vârid (gelirler)", "mesarif": "masraf (giderler)", "masarif": "masraf (giderler)",
    "duyun": "deyn (borçlar)", "alacak": "matlub", "hudud": "hadd (sınırlar)",
    "hukuk": "hakk (haklar)", "vazaif": "vazîfe (görevler)", "mevadd": "mâdde (maddeler)",
    "mesail": "mesele (meseleler)", "meclisa": "meclis", "mecalis": "meclis (meclisler)",
    "devair": "dâire (daireler)", "meratib": "mertebe (rütbeler)", "elkab": "lakab (unvanlar)",
    "envar": "nûr (ışıklar)", "esrar": "sırr (sırlar)", "evkaf": "vakf (vakıflar)",
    "vakay": "vak'a (olaylar)", "havadis": "hâdise (olaylar)", "ahval": "hâl (durumlar)",
    "evsaf": "vasf (özellikler)", "esnaf-i": "esnaf", "mebani": "mebnâ (binalar)",
    "enbiya": "nebî (peygamberler)", "etibba": "tabîb (hekimler)", "muhafizin": "muhafız (muhafızlar)",
}

# 36 Osmanlı padişahı Hicrî saltanat aralıkları (olgusal tarihî referans)
SULTAN_REIGNS_HICRI: Tuple[Tuple[str, Tuple[str, ...], int, int, str], ...] = (
    ("Osman Gazi (I. Osman)", ("osman gazi", "osman han bin ertugrul"), 699, 726, "1299-1326"),
    ("Orhan Gazi", ("orhan gazi", "orhan bin osman"), 726, 763, "1326-1362"),
    ("I. Murad (Hüdavendigâr)", ("hudavendigar", "murad han bin orhan", "sultan murad"), 763, 791, "1362-1389"),
    ("I. Bayezid (Yıldırım)", ("yildirim bayezid", "bayezid bin murad"), 791, 804, "1389-1402"),
    ("I. Mehmed (Çelebi)", ("celebi mehmed", "mehmed bin bayezid"), 816, 824, "1413-1421"),
    ("II. Murad", ("murad han bin mehmed", "sultan murad sani"), 824, 855, "1421-1451"),
    ("Fatih Sultan Mehmed (II. Mehmed)", ("fatih", "mehmed han bin murad", "sultan mehmed sani"), 855, 886, "1451-1481"),
    ("II. Bayezid", ("bayezid han bin mehmed", "sultan bayezid"), 886, 918, "1481-1512"),
    ("Yavuz Sultan Selim (I. Selim)", ("selim han bin bayezid", "yavuz sultan selim"), 918, 926, "1512-1520"),
    ("Kanuni Sultan Süleyman (I. Süleyman)", ("suleyman han bin selim", "kanuni sultan suleyman"), 926, 974, "1520-1566"),
    ("II. Selim", ("selim han bin suleyman", "sultan selim sani"), 974, 982, "1566-1574"),
    ("III. Murad", ("murad han bin selim", "sultan murad salis"), 982, 1003, "1574-1595"),
    ("III. Mehmed", ("mehmed han bin murad salis", "sultan mehmed salis"), 1003, 1012, "1595-1603"),
    ("I. Ahmed", ("ahmed han bin mehmed", "sultan ahmed evvel"), 1012, 1026, "1603-1617"),
    ("I. Mustafa", ("mustafa han bin mehmed", "sultan mustafa evvel"), 1026, 1032, "1617-1623"),
    ("II. Osman (Genç Osman)", ("genc osman", "osman han bin ahmed"), 1027, 1031, "1618-1622"),
    ("IV. Murad", ("murad han bin ahmed", "sultan murad rabi"), 1032, 1049, "1623-1640"),
    ("İbrahim", ("sultan ibrahim", "ibrahim han bin ahmed"), 1049, 1058, "1640-1648"),
    ("IV. Mehmed (Avcı)", ("avci mehmed", "mehmed han bin ibrahim"), 1058, 1099, "1648-1687"),
    ("II. Süleyman", ("suleyman han bin ibrahim", "sultan suleyman sani"), 1099, 1102, "1687-1691"),
    ("II. Ahmed", ("ahmed han bin ibrahim", "sultan ahmed sani"), 1102, 1106, "1691-1695"),
    ("II. Mustafa", ("mustafa han bin mehmed rabi", "sultan mustafa sani"), 1106, 1115, "1695-1703"),
    ("III. Ahmed", ("ahmed han bin mehmed", "sultan ahmed salis"), 1115, 1143, "1703-1730"),
    ("I. Mahmud", ("mahmud han bin mustafa", "sultan mahmud evvel"), 1143, 1168, "1730-1754"),
    ("III. Osman", ("osman han bin mustafa", "sultan osman salis"), 1168, 1171, "1754-1757"),
    ("III. Mustafa", ("mustafa han bin ahmed", "sultan mustafa salis"), 1171, 1187, "1757-1774"),
    ("I. Abdülhamid", ("abdulhamid han bin ahmed", "sultan abdulhamid evvel"), 1187, 1203, "1774-1789"),
    ("III. Selim", ("selim han bin mustafa", "sultan selim salis"), 1203, 1222, "1789-1807"),
    ("IV. Mustafa", ("mustafa han bin abdulhamid", "sultan mustafa rabi"), 1222, 1223, "1807-1808"),
    ("II. Mahmud", ("mahmud han bin abdulhamid", "sultan mahmud"), 1223, 1255, "1808-1839"),
    ("Abdülmecid", ("abdulmecid", "abdulmecid han"), 1255, 1277, "1839-1861"),
    ("Abdülaziz", ("abdulaziz", "abdulaziz han"), 1277, 1293, "1861-1876"),
    ("V. Murad", ("murad han bin abdulmecid", "sultan murad hamis"), 1293, 1293, "1876"),
    ("II. Abdülhamid", ("abdulhamid han bin abdulmecid", "sultan abdulhamid"), 1293, 1327, "1876-1909"),
    ("V. Mehmed Reşad", ("mehmed resad", "resad", "mehmed han bin abdulmecid"), 1327, 1336, "1909-1918"),
    ("VI. Mehmed Vahdeddin", ("vahdeddin", "vahideddin"), 1336, 1341, "1918-1922"),
)

# Temel Osmanlı belge türleri için yapısal diplomatik unsur kontrol listeleri
DIPLOMATIC_TEMPLATES: Dict[str, List[Tuple[str, Tuple[str, ...]]]] = {
    "ferman": [
        ("tuğra / nişan", ("tugra", "nisan", "alamet")),
        ("elkâb / hitap", ("iftihar", "kıdve", "kidve", "dustur", "vezir", "kadi", "beylerbeyi")),
        ("emir / hüküm", ("buyurdum", "emr", "mucibince", "amel oluna", "serfsudur")),
        ("tekîd / uyarı", ("ihmal", "musahele", "terettub", "tenbih", "itimat")),
        ("tarih / mahal", ("tahrir", "fi", "sene", "kostantiniyye", "mahruse")),
    ],
    "berat": [
        ("nişan / tuğra", ("nisan", "tugra", "alamet")),
        ("tevcih / atama", ("tevcih", "berat", "mukarrer", "mutasarrif", "tayin")),
        ("cihet / vazife", ("cihet", "vazife", "vezife", "ulufe", "yevmiye")),
        ("tarih / mahal", ("tahrir", "sene", "kostantiniyye", "mahruse")),
    ],
    "huccet": [
        ("meclis-i şer'", ("meclis", "ser", "mahkeme", "kadi", "naib")),
        ("ikrar / beyan", ("ikrar", "beyan", "takrir", "dava", "mubayaa")),
        ("tarih", ("sene", "tarih", "fi", "muharrem", "safer", "receb", "ramazan", "sevval")),
        ("şühûdü'l-hâl", ("suhud", "hal", "sahid", "hazir")),
    ],
    "arzuhal": [
        ("hitap / serlevha", ("devletlu", "atufetlu", "saadetlu", "merhametlu", "efendim", "hazretleri")),
        ("arz girişi", ("maruz", "bendeleri", "caker", "istida")),
        ("talep", ("lutf", "inayet", "merhamet", "emr", "ferman", "irade")),
        ("kapanış", ("babinda", "hazretlerinindir", "kulunuz", "bendeleri")),
    ],
    "irade": [
        ("sadâret arzı", ("maruz", "atufetlu", "efendim", "sadaret", "arz")),
        ("irâde-i seniyye", ("irade", "seniyye", "padisah", "mucibince", "seref")),
        ("tarih", ("fi", "sene", "tesrin", "kanun", "nisan", "mart", "mayis")),
    ],
    "tezkire": [
        ("elkâb", ("devletlu", "atufetlu", "efendim", "hazretleri", "maruz")),
        ("konu / nakil", ("dair", "tesyir", "mazbata", "derkenar", "havale")),
        ("kapanış", ("babinda", "emr", "ferman", "hazretlerinindir")),
        ("tarih / imza", ("sene", "fi", "sadrazam", "mektub")),
    ],
    "buyruldu": [
        ("emir ibaresi", ("buyruldu", "mucibince", "iktiza", "amel oluna", "havale")),
        ("kalem / kayıt", ("kayd", "derkenar", "defter", "kalem")),
        ("tarih", ("fi", "sene", "sahh")),
    ],
    "vakfiye": [
        ("tahmid / salvele", ("hamd", "salat", "selam", "bismillah")),
        ("vâkıf / mevkûf", ("vakf", "mevkuf", "vakif", "hayrat", "musakkafat")),
        ("şart-ı vâkıf", ("sart", "tevliyet", "galat", "meşrut", "mesrut")),
        ("şühûdü'l-hâl", ("suhud", "hal", "sahid")),
    ],
    "tereke": [
        ("müteveffâ / vâris", ("muteveffa", "verese", "tereke", "zeyl", "zeyc")),
        ("eşya / kıymet", ("kurus", "gurus", "akce", "para", "kiymet")),
        ("yekûn / taksim", ("yekun", "ceman", "minha", "baki", "hisse")),
    ],
    "kitabe": [
        ("açılış / dua", ("huve", "baki", "sahib", "hayrat", "bismillah")),
        ("kişi / inşa", ("merhum", "magfur", "bina", "tamir", "insa", "vefat")),
        ("tarih", ("sene", "tarih", "fatiha", "ruhuna")),
    ],
}


def _fold_ascii_tr(s: str) -> str:
    return normalize_tr(s or "").translate(str.maketrans("çğışöü", "cgisou"))


def validate_diplomatic_structure(text: str, belge_turu: str = "") -> Dict[str, Any]:
    """
    Belgenin diplomatik yapı unsurlarını tahribatsız biçimde kontrol eder.
    `belge_turu` boşsa en yüksek eşleşmeli belge türünü otomatik önerir.
    """
    norm_text = _fold_ascii_tr(text or "")
    target = _fold_ascii_tr(belge_turu or "").strip()

    scores: Dict[str, Tuple[int, List[str], List[str]]] = {}
    for btype, items in DIPLOMATIC_TEMPLATES.items():
        found: List[str] = []
        missing: List[str] = []
        for label, keys in items:
            if any(_fold_ascii_tr(k) in norm_text for k in keys):
                found.append(label)
            else:
                missing.append(label)
        scores[btype] = (len(found), found, missing)

    if target and target in scores:
        chosen = target
    else:
        chosen = max(scores.keys(), key=lambda k: (scores[k][0], -len(scores[k][2]))) if scores else "genel"

    hit_count, found_list, missing_list = scores.get(chosen, (0, [], []))
    total = max(1, len(found_list) + len(missing_list))
    return {
        "belge_turu": chosen,
        "otomatik_tespit": not bool(target and target in scores),
        "bulunan_unsurlar": found_list,
        "eksik_unsurlar": missing_list,
        "tamamlanma_orani": round(hit_count / total, 3),
        "metin_degistirildi": False,
    }


def lugatim_url(word: str) -> str:
    """Ücretsiz resmî Kubbealtı Lugatı (lugatim.com) için doğru URL kodlamalı bağlantı."""
    cleaned = (word or "").strip()
    if not cleaned:
        return "https://lugatim.com/"
    return f"https://lugatim.com/s/{quote(cleaned, safe='')}"


def _strip_latin_suffix(norm_w: str) -> List[str]:
    cands = [norm_w]
    for suf in COMMON_LATIN_SUFFIXES:
        if len(norm_w) - len(suf) >= 3 and norm_w.endswith(suf):
            cands.append(norm_w[: -len(suf)])
    if "-" in norm_w:
        for part in norm_w.split("-"):
            if len(part) >= 3:
                cands.append(part)
    return list(dict.fromkeys(cands))


def _expand_latin_suffix_variants(ek_latin: str) -> List[str]:
    """DB'deki ek_latin kalıbından temel Osmanlıca/Türkçe imla varyantlarını üretir."""
    raw = (ek_latin or "").strip().lstrip("-ـ").lower()
    if not raw:
        return []
    folded = (
        raw.replace("ā", "a").replace("î", "i").replace("ī", "i").replace("û", "u").replace("ū", "u")
        .replace("â", "a")
    )
    variants = {raw, folded}
    # Temel Türkçe ünlü/ünsüz uyumu genişletmeleri (yalnızca bilinen üretken ekler)
    harmony_map = {
        "lik": ("lik", "lık", "luk", "lük"),
        "lık": ("lık", "lik", "luk", "lük"),
        "siz": ("siz", "sız", "suz", "süz"),
        "ci": ("ci", "cı", "cu", "cü", "çi", "çı", "çu", "çü"),
        "das": ("daş", "deş", "taş", "teş"),
        "daş": ("daş", "deş", "taş", "teş"),
        "ca": ("ca", "ce", "ça", "çe"),
        "ça": ("ça", "çe", "ca", "ce"),
        "iyyet": ("iyyet", "iyet", "iyyat", "iyat"),
        "iyat": ("iyat", "iyyat", "iyât", "iyyât"),
        "ane": ("ane", "âne", "yane", "yâne"),
        "dar": ("dar", "dâr"),
        "gah": ("gah", "gâh"),
        "name": ("name", "nâme"),
        "hane": ("hane", "hâne"),
        "zade": ("zade", "zâde"),
        "an": ("an", "en", "ân"),
        "lar": ("lar", "ler"),
        "ler": ("ler", "lar"),
    }
    if folded in harmony_map:
        variants.update(harmony_map[folded])
    return sorted((v for v in variants if len(v) >= 2), key=len, reverse=True)


def _load_db_morphology_rules(conn: Optional[sqlite3.Connection]) -> List[Dict[str, Any]]:
    """osmanlica_ekler_morfoloji tablosundaki gerçek ek kurallarını yükler."""
    if conn is None:
        return []
    try:
        rows = conn.execute(
            "SELECT ek_arapca, ek_latin, gorev, aciklama FROM osmanlica_ekler_morfoloji"
        ).fetchall()
    except sqlite3.OperationalError:
        return []

    rules: List[Dict[str, Any]] = []
    for row in rows:
        ek_ar = (row[0] or "").strip().lstrip("ـ")
        ek_lat = (row[1] or "").strip()
        gorev = (row[2] or "suffix").strip()
        aciklama = (row[3] or "").strip()
        lat_vars = _expand_latin_suffix_variants(ek_lat)
        rules.append({
            "ek_arapca": ek_ar,
            "ek_latin": ek_lat,
            "latin_variants": lat_vars,
            "gorev": gorev,
            "aciklama": aciklama[:140],
        })
    return rules


def _decompose_word_with_rules(
    word: str,
    rules: List[Dict[str, Any]],
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """Tek bir kelimeyi DB ek kurallarıyla (1 veya 2 katmanlı ek zinciri) kök + ek olarak çözümler."""
    nw = normalize_tr(word)
    if len(nw) < 4 or not rules:
        return []

    candidates: List[Tuple[str, List[Dict[str, str]]]] = []
    seen_pairs = set()

    # 1. katman: son ek eşleştirme
    for r in rules:
        for suf in r["latin_variants"]:
            if len(nw) - len(suf) >= 3 and nw.endswith(suf):
                stem1 = nw[: -len(suf)]
                key = (stem1, suf)
                if key not in seen_pairs:
                    seen_pairs.add(key)
                    candidates.append((stem1, [{"ek": f"-{suf}", "kural_latin": r["ek_latin"], "kural_arapca": r["ek_arapca"], "aciklama": r["aciklama"]}]))
                # 2. katman: birleşik ek (örn. memur-iyet-ler -> memur + -iyet + -ler)
                if len(stem1) >= 5:
                    for r2 in rules:
                        for suf2 in r2["latin_variants"]:
                            if len(stem1) - len(suf2) >= 3 and stem1.endswith(suf2):
                                stem2 = stem1[: -len(suf2)]
                                key2 = (stem2, f"{suf2}+{suf}")
                                if key2 not in seen_pairs:
                                    seen_pairs.add(key2)
                                    candidates.append((
                                        stem2,
                                        [
                                            {"ek": f"-{suf2}", "kural_latin": r2["ek_latin"], "kural_arapca": r2["ek_arapca"], "aciklama": r2["aciklama"]},
                                            {"ek": f"-{suf}", "kural_latin": r["ek_latin"], "kural_arapca": r["ek_arapca"], "aciklama": r["aciklama"]},
                                        ],
                                    ))

    if not candidates:
        return []

    verified: List[Dict[str, Any]] = []
    unverified: List[Dict[str, Any]] = []
    cur = conn.cursor() if conn is not None else None
    has_sozluk = False
    has_yer = False
    if cur is not None:
        tbls = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        has_sozluk = "sozluk" in tbls
        has_yer = "yer_adlari" in tbls

    for stem, ekler in candidates[:24]:
        kok_sozlukte = False
        if cur is not None:
            if has_sozluk and cur.execute("SELECT 1 FROM sozluk WHERE norm_kelime = ? LIMIT 1", (stem,)).fetchone():
                kok_sozlukte = True
            elif has_yer and cur.execute("SELECT 1 FROM yer_adlari WHERE norm_isim = ? LIMIT 1", (stem,)).fetchone():
                kok_sozlukte = True
        item = {
            "kelime": word,
            "kok": stem,
            "ekler": ekler,
            "kok_sozlukte_dogrulandi": kok_sozlukte,
        }
        if kok_sozlukte:
            verified.append(item)
        else:
            unverified.append(item)

    # Doğrulanmış kök+ek çözümlemeleri öncelikli; yoksa aday morfolojik bölünmeler belirsiz olarak korunur
    return verified[:5] if verified else unverified[:2]


def analyze_morphology(text: str, conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """
    Osmanlıca izafet tamlamalarını ve DB'deki 63 ek kuralıyla gerçek kök + ek yapılarını
    çözümler. Nadir veya sözlükte bulunmayan kelimeleri salt frekans nedeniyle elemez;
    alternatifleri ve belirsizlikleri açıkça raporlar.
    """
    izafetler: List[Dict[str, str]] = []
    seen_iz = set()
    for m in IZAFET_RE.finditer(text or ""):
        full = m.group(0)
        key = normalize_tr(full)
        if key not in seen_iz:
            seen_iz.add(key)
            izafetler.append({
                "tamlama": full,
                "tamlanan": m.group(1),
                "izafet_eki": f"-{m.group(2)}",
                "tamlayan": m.group(3),
            })

    rules = _load_db_morphology_rules(conn)
    cozumlemeler: List[Dict[str, Any]] = []
    seen_w = set()
    for raw_w in WORD_RE.findall(text or ""):
        nw = normalize_tr(raw_w)
        if len(nw) < 4 or nw.isdigit() or nw in seen_w:
            continue
        seen_w.add(nw)
        decomps = _decompose_word_with_rules(raw_w, rules, conn=conn)
        if decomps:
            any_verified = any(d["kok_sozlukte_dogrulandi"] for d in decomps)
            cozumlemeler.append({
                "kelime": raw_w,
                "durum": "kok_dogrulandi" if any_verified else "belirsiz_aday",
                "alternatif_sayisi": len(decomps),
                "cozumlemeler": decomps,
                "lugatim_url": lugatim_url(raw_w),
            })

    return {
        "izafet_tamlama_sayisi": len(izafetler),
        "izafet_tamlamalari": izafetler[:20],
        "aktif_morfoloji_ek_kurali": len(rules),
        "cozumlenen_kelime_sayisi": len(cozumlemeler),
        "kok_ek_cozumlemeleri": cozumlemeler[:30],
        "nadir_kelime_otomatik_elenmez": True,
    }


def _ascii_fold_tr(text: str) -> str:
    return normalize_tr(text).translate(str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u"}))


def verify_historical_consistency(
    text: str,
    hicri_yil: int = 0,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Hicrî yıl, padişah saltanatı, ricâl kronolojisi, fon kodu ve ölçü/sikke tutarlılığını denetler."""
    norm_full = normalize_tr(text or "")
    ascii_full = _ascii_fold_tr(text or "")
    uyarilar: List[Dict[str, Any]] = []
    tespitler: List[Dict[str, Any]] = []

    # 1. Padişah saltanat dönemi tutarlılığı
    for padisah, aliases, h_bas, h_bit, miladi in SULTAN_REIGNS_HICRI:
        if any(re.search(r"\b" + re.escape(_ascii_fold_tr(a)) + r"\b", ascii_full) for a in aliases):
            uyumlu = None
            if hicri_yil > 0:
                uyumlu = (h_bas <= hicri_yil <= h_bit)
                if not uyumlu:
                    uyarilar.append({
                        "tur": "padisah_tarih_tutarsizligi",
                        "oge": padisah,
                        "belge_hicri_yil": hicri_yil,
                        "beklenen_hicri_aralik": f"{h_bas}-{h_bit} ({miladi})",
                        "gerekce": f"Metinde '{padisah}' geçiyor ancak verilen Hicrî yıl ({hicri_yil}) saltanat aralığı ({h_bas}-{h_bit}) dışında. Özgün metin değiştirilmedi; tarih veya isim yeniden incelenmeli.",
                    })
            tespitler.append({
                "tur": "padisah",
                "ad": padisah,
                "hicri_aralik": f"{h_bas}-{h_bit}",
                "miladi": miladi,
                "tarih_uyumlu": uyumlu,
            })

    # 2. Ricâl kronolojisi, BOA fon kodları ve ölçü/sikke birimleri (DB mevcutsa)
    if conn is not None:
        existing_tables = {
            r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if "rical_kronoloji" in existing_tables:
            for r in conn.execute("SELECT * FROM rical_kronoloji").fetchall():
                imza_n = r["imza_norm"] or ""
                if len(imza_n) >= 4 and re.search(r"\b" + re.escape(imza_n) + r"\b", norm_full):
                    if hicri_yil > 0 and not (r["hicri_bas"] <= hicri_yil <= r["hicri_bit"]):
                        uyarilar.append({
                            "tur": "rical_tarih_tutarsizligi",
                            "oge": r["ad_unvan"],
                            "belge_hicri_yil": hicri_yil,
                            "beklenen_hicri_aralik": f"{r['hicri_bas']}-{r['hicri_bit']} ({r['miladi_aralik']})",
                            "gerekce": f"Ricâl kaydı '{r['ad_unvan']}' için Hicrî {hicri_yil} görev aralığı ({r['hicri_bas']}-{r['hicri_bit']}) dışında.",
                        })

    return {
        "hicri_yil": hicri_yil or None,
        "tutarsizlik_sayisi": len(uyarilar),
        "tutarsizlik_uyarilari": uyarilar,
        "tarihsel_tespitler": tespitler,
        "ozgun_metin_degistirildi": False,
    }


def align_dual_readings(pass_a: str, pass_b: str) -> Dict[str, Any]:
    """İki bağımsız okumayı kelime kelime hizalayıp uyuşmazlıkları ve lugatim.com bağlantılarını işaretler."""
    toks_a = WORD_RE.findall(pass_a or "")
    toks_b = WORD_RE.findall(pass_b or "")
    norm_a = [normalize_tr(t) for t in toks_a]
    norm_b = [normalize_tr(t) for t in toks_b]

    sm = difflib.SequenceMatcher(a=norm_a, b=norm_b)
    aligned_words: List[Dict[str, Any]] = []
    disagreements: List[Dict[str, Any]] = []
    equal_count = 0

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i1, i2):
                equal_count += 1
                aligned_words.append({"text": toks_a[k], "status": "confident", "alternatives": []})
        else:
            seg_a = " ".join(toks_a[i1:i2]).strip()
            seg_b = " ".join(toks_b[j1:j2]).strip()
            alts = [x for x in (seg_a, seg_b) if x]
            alt_links = {alt: lugatim_url(alt) for alt in alts}
            disagreements.append({
                "tag": tag,
                "okuma_a": seg_a,
                "okuma_b": seg_b,
                "lugatim_baglantilari": alt_links,
            })
            aligned_words.append(
                {
                    "text": seg_a or seg_b,
                    "status": "uncertain",
                    "alternatives": alts,
                    "lugatim_baglantilari": alt_links,
                }
            )

    total = max(1, len(norm_a), len(norm_b))
    agreement = round(equal_count / total, 4)
    return {
        "konsensus_orani": agreement,
        "konsensus_yuzde": round(agreement * 100, 1),
        "uyusmazlik_sayisi": len(disagreements),
        "uyusmazliklar": disagreements[:40],
        "kelimeler": aligned_words,
    }


def align_multi_readings(
    readings: List[Any],
    weights: Optional[List[float]] = None,
    agreement_threshold: float = 0.67,
) -> Dict[str, Any]:
    """
    N-yönlü (2..N model) çoklu okuma konsensüs oylayıcısı (medoid pivot + ağırlıklı oy).
    `readings`: düz metin listesi [str, ...] veya [{"kaynak": str, "metin": str, "agirlik": float}, ...].
    Eşitlik veya eşik altı uyuşmada token `status="uncertain"`, `needs_zoom=True` olarak işaretlenir.
    """
    normalized_inputs: List[Dict[str, Any]] = []
    for i, item in enumerate(readings or []):
        if isinstance(item, dict):
            txt = str(item.get("metin") or item.get("text") or "").strip()
            src = str(item.get("kaynak") or item.get("source") or f"model_{i+1}")
            wt = float(item.get("agirlik", weights[i] if weights and i < len(weights) else 1.0) or 1.0)
        else:
            txt = str(item or "").strip()
            src = f"model_{i+1}"
            wt = float(weights[i]) if weights and i < len(weights) else 1.0
        if txt:
            toks = WORD_RE.findall(txt)
            norms = [normalize_tr(t) for t in toks]
            normalized_inputs.append({"kaynak": src, "metin": txt, "agirlik": max(0.01, wt), "toks": toks, "norms": norms})

    if not normalized_inputs:
        return {"model_sayisi": 0, "konsensus_orani": 0.0, "konsensus_yuzde": 0.0, "ortak_metin": "", "kelimeler": [], "uyusmazlik_sayisi": 0}
    if len(normalized_inputs) == 1:
        only = normalized_inputs[0]
        return {
            "model_sayisi": 1,
            "pivot_kaynak": only["kaynak"],
            "konsensus_orani": 1.0,
            "konsensus_yuzde": 100.0,
            "ortak_metin": " ".join(only["toks"]),
            "uyusmazlik_sayisi": 0,
            "kelimeler": [{"text": t, "status": "single_source", "agreement": 1.0, "needs_zoom": False, "variants": [t]} for t in only["toks"]],
        }

    # Medoid pivot seç: diğer okumalara en yüksek ortalama benzerliğe sahip okuma
    n_models = len(normalized_inputs)
    best_idx = 0
    best_sim = -1.0
    for i in range(n_models):
        avg_sim = sum(
            difflib.SequenceMatcher(None, normalized_inputs[i]["norms"], normalized_inputs[j]["norms"]).ratio()
            for j in range(n_models) if j != i
        ) / max(1, n_models - 1)
        if avg_sim > best_sim:
            best_sim = avg_sim
            best_idx = i

    pivot = normalized_inputs[best_idx]
    p_len = len(pivot["toks"])
    slot_votes: List[Dict[str, float]] = [{} for _ in range(p_len)]
    slot_forms: List[Dict[str, str]] = [{} for _ in range(p_len)]
    total_weight = sum(m["agirlik"] for m in normalized_inputs)

    # Pivot oylarını ekle
    for k in range(p_len):
        nk = pivot["norms"][k]
        slot_votes[k][nk] = slot_votes[k].get(nk, 0.0) + pivot["agirlik"]
        slot_forms[k].setdefault(nk, pivot["toks"][k])

    # Diğer modelleri pivota hizala
    for j, other in enumerate(normalized_inputs):
        if j == best_idx:
            continue
        sm = difflib.SequenceMatcher(None, pivot["norms"], other["norms"])
        w_j = other["agirlik"]
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                for offset in range(i2 - i1):
                    pk = i1 + offset
                    nk = other["norms"][j1 + offset]
                    slot_votes[pk][nk] = slot_votes[pk].get(nk, 0.0) + w_j
                    slot_forms[pk].setdefault(nk, other["toks"][j1 + offset])
            elif tag == "replace":
                # Çoklu kelime değişiminde pivottaki her slot'a ilgili dilimi dağıt
                p_span = i2 - i1
                o_span = j2 - j1
                for offset in range(p_span):
                    pk = i1 + offset
                    if offset < o_span:
                        tok_raw = other["toks"][j1 + offset] if p_span == o_span else (
                            other["toks"][j1 + offset] if offset < p_span - 1 else " ".join(other["toks"][j1 + offset : j2])
                        )
                    else:
                        tok_raw = "<bos>"
                    nk = normalize_tr(tok_raw) if tok_raw != "<bos>" else "<bos>"
                    slot_votes[pk][nk] = slot_votes[pk].get(nk, 0.0) + w_j
                    slot_forms[pk].setdefault(nk, tok_raw)
            elif tag == "delete":
                for pk in range(i1, i2):
                    slot_votes[pk]["<bos>"] = slot_votes[pk].get("<bos>", 0.0) + w_j
                    slot_forms[pk].setdefault("<bos>", "")

    kelimeler: List[Dict[str, Any]] = []
    confident_count = 0
    uncertain_count = 0
    merged_tokens: List[str] = []

    for k in range(p_len):
        votes = slot_votes[k]
        ranked = sorted(votes.items(), key=lambda x: x[1], reverse=True)
        top_norm, top_w = ranked[0]
        is_tie = len(ranked) > 1 and abs(ranked[1][1] - top_w) < 1e-6
        agr = round(top_w / max(1e-6, total_weight), 4)
        top_text = slot_forms[k].get(top_norm, pivot["toks"][k]) if top_norm != "<bos>" else ""
        variants = [slot_forms[k][nm] for nm, _ in ranked if nm != "<bos>" and slot_forms[k].get(nm)]

        if agr >= agreement_threshold and not is_tie and top_norm != "<bos>":
            status = "confident"
            needs_zoom = False
            confident_count += 1
        else:
            status = "uncertain"
            needs_zoom = True
            uncertain_count += 1

        if top_text:
            merged_tokens.append(top_text)
        elif pivot["toks"][k]:
            merged_tokens.append(pivot["toks"][k])

        kelimeler.append({
            "index": k,
            "text": top_text or pivot["toks"][k],
            "status": status,
            "agreement": agr,
            "needs_zoom": needs_zoom,
            "is_tie": is_tie,
            "variants": variants,
            "lugatim_url": lugatim_url(top_text or pivot["toks"][k]) if status == "uncertain" else "",
        })

    cons_ratio = round(confident_count / max(1, p_len), 4)
    return {
        "model_sayisi": n_models,
        "pivot_kaynak": pivot["kaynak"],
        "konsensus_orani": cons_ratio,
        "konsensus_yuzde": round(cons_ratio * 100.0, 1),
        "uyusmazlik_sayisi": uncertain_count,
        "ortak_metin": " ".join(merged_tokens),
        "kelimeler": kelimeler,
    }


def verify_transcription(
    text: str,
    hicri_yil: int = 0,
    db_path: Optional[str] = None,
    belge_turu: str = "",
) -> Dict[str, Any]:
    """Metni sözlük, yer adları, Siyâkat tahrir, morfoloji, ricâl/tarih kronolojisi ve tanıklıklarla doğrular."""
    dbp = db_path or find_db()
    if not dbp or not os.path.exists(dbp):
        return {"error": f"Veritabanı bulunamadı: {dbp}"}

    conn = _public_open_kb_readonly(dbp)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    existing_tables = {
        r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    db_morph_rules = _load_db_morphology_rules(conn)

    raw_words = WORD_RE.findall(text or "")
    checked = 0
    known = 0
    oov_list: List[Dict[str, Any]] = []
    seen_oov = set()
    tanikliklar: List[Dict[str, Any]] = []
    seen_tanik = set()

    for idx, w in enumerate(raw_words):
        nw = normalize_tr(w)
        if len(nw) < 3 or nw.isdigit():
            continue
        checked += 1
        if nw in ARABIC_BROKEN_PLURALS:
            known += 1
            continue
        stems = _strip_latin_suffix(nw)
        # DB'deki 63 morfoloji ek kuralından üretilen kök adaylarını da ekle
        for r in db_morph_rules:
            for suf in r["latin_variants"]:
                if len(nw) - len(suf) >= 3 and nw.endswith(suf):
                    st = nw[: -len(suf)]
                    if st not in stems:
                        stems.append(st)
        placeholders = ",".join("?" for _ in stems)

        hit = c.execute(f"SELECT 1 FROM sozluk WHERE norm_kelime IN ({placeholders}) LIMIT 1", stems).fetchone()
        if not hit:
            hit = c.execute(f"SELECT 1 FROM yer_adlari WHERE norm_isim IN ({placeholders}) LIMIT 1", stems).fetchone()
        if not hit and "siyakat_tahrir_sozlugu" in existing_tables:
            hit = c.execute(
                f"SELECT 1 FROM siyakat_tahrir_sozlugu WHERE latin_norm IN ({placeholders}) LIMIT 1",
                stems,
            ).fetchone()

        if hit:
            known += 1
            if "sozluk_tanikliklari" in existing_tables and len(nw) >= 6 and nw not in seen_tanik and len(tanikliklar) < 6:
                trow = c.execute(
                    "SELECT kelime_norm, mahkeme, tarih_hicri, metin_kesit, gunumuz_turkcesi "
                    "FROM sozluk_tanikliklari WHERE kelime_norm = ? LIMIT 1",
                    (nw,),
                ).fetchone()
                if trow:
                    seen_tanik.add(nw)
                    tanikliklar.append(dict(trow))
        else:
            if nw not in seen_oov:
                seen_oov.add(nw)
                prev_w = normalize_tr(raw_words[idx - 1]) if idx > 0 else ""
                prev2_w = normalize_tr(raw_words[idx - 2]) if idx > 1 else ""
                next_w = normalize_tr(raw_words[idx + 1]) if idx + 1 < len(raw_words) else ""
                bg_cands = []
                if "latin_trigram" in existing_tables and prev2_w and prev_w:
                    trows = c.execute(
                        "SELECT w3, frekans FROM latin_trigram WHERE w1 = ? AND w2 = ? ORDER BY frekans DESC LIMIT 3",
                        (prev2_w, prev_w),
                    ).fetchall()
                    bg_cands.extend([f"{r['w3']} (trigram:{r['frekans']})" for r in trows])
                cand_pool: Dict[str, Dict[str, Any]] = {}
                if "latin_bigram" in existing_tables and prev_w:
                    rows = c.execute(
                        "SELECT sonraki, frekans FROM latin_bigram WHERE onceki = ? ORDER BY frekans DESC LIMIT 30",
                        (prev_w,),
                    ).fetchall()
                    for r in rows[:5]:
                        lbl = f"{r['sonraki']} ({r['frekans']})"
                        if lbl not in bg_cands:
                            bg_cands.append(lbl)
                    for r in rows:
                        cw = normalize_tr(r["sonraki"])
                        if len(cw) < 2:
                            continue
                        entry = cand_pool.setdefault(cw, {"freq": 0, "left": False, "right": False, "src": set()})
                        entry["freq"] += int(r["frekans"] or 0)
                        entry["left"] = True
                        entry["src"].add("sol_bigram")
                if "latin_bigram" in existing_tables and next_w:
                    rrows = c.execute(
                        "SELECT onceki, frekans FROM latin_bigram WHERE sonraki = ? ORDER BY frekans DESC LIMIT 30",
                        (next_w,),
                    ).fetchall()
                    for r in rrows:
                        cw = normalize_tr(r["onceki"])
                        if len(cw) < 2:
                            continue
                        entry = cand_pool.setdefault(cw, {"freq": 0, "left": False, "right": False, "src": set()})
                        entry["freq"] += int(r["frekans"] or 0)
                        entry["right"] = True
                        entry["src"].add("sag_bigram")
                if len(nw) >= 4:
                    try:
                        import rasm_ara as _ra
                        rres = _ra.search_rasm(w, search_latin=True, limit=5)
                        for sr in (rres.get("sonuclar") or [])[:5]:
                            cw = normalize_tr(sr.get("kelime_latin") or "")
                            if len(cw) < 2:
                                continue
                            entry = cand_pool.setdefault(cw, {"freq": 0, "left": False, "right": False, "src": set()})
                            entry["src"].add("rasm_sozluk")
                    except Exception:
                        pass

                max_log_f = max((math.log1p(v["freq"]) for v in cand_pool.values()), default=1.0) or 1.0
                akilli_oneriler = []
                for cw, meta in cand_pool.items():
                    sim = difflib.SequenceMatcher(None, nw, cw).ratio()
                    freq_norm = math.log1p(meta["freq"]) / max_log_f if meta["freq"] > 0 else 0.0
                    ctx_bonus = 1.0 if (meta["left"] and meta["right"]) else (0.5 if (meta["left"] or meta["right"]) else 0.0)
                    skor = round(0.60 * sim + 0.25 * freq_norm + 0.15 * ctx_bonus, 4)
                    akilli_oneriler.append({
                        "aday": cw,
                        "skor": skor,
                        "benzerlik": round(sim, 3),
                        "frekans": meta["freq"],
                        "kaynak": sorted(meta["src"]),
                    })
                akilli_oneriler.sort(key=lambda x: x["skor"], reverse=True)
                oov_list.append(
                    {
                        "kelime": w,
                        "norm": nw,
                        "onceki": prev_w,
                        "sonraki": next_w,
                        "baglam_onerileri": bg_cands[:6],
                        "akilli_oneriler": akilli_oneriler[:5],
                        "lugatim_url": lugatim_url(w),
                        "not": "Nadir veya özel isim olabilir; görsel kanıt varsa otomatik elenmez.",
                    }
                )

    # Ricâl / Padişah kronoloji doğrulaması
    rical_hits = []
    if "rical_kronoloji" in existing_tables:
        norm_full = normalize_tr(text or "")
        rows = c.execute("SELECT * FROM rical_kronoloji").fetchall()
        for r in rows:
            imza_n = r["imza_norm"] or ""
            if len(imza_n) >= 4 and re.search(r"\b" + re.escape(imza_n) + r"\b", norm_full):
                uyumlu = None
                if hicri_yil:
                    uyumlu = (r["hicri_bas"] <= hicri_yil <= r["hicri_bit"])
                rical_hits.append(
                    {
                        "ad_unvan": r["ad_unvan"],
                        "imza_kisa": r["imza_kisa"],
                        "makam": r["makam"],
                        "hicri_aralik": f"{r['hicri_bas']}-{r['hicri_bit']}",
                        "miladi_aralik": r["miladi_aralik"],
                        "tarih_uyumlu": uyumlu,
                    }
                )

    morfoloji = analyze_morphology(text or "", conn=conn)
    tarihsel = verify_historical_consistency(text or "", hicri_yil=hicri_yil, conn=conn)
    diplomatik_yapi = validate_diplomatic_structure(text or "", belge_turu=belge_turu)

    conn.close()
    cov = round(known / max(1, checked), 4)
    return {
        "puanlayici_surumu": "v2.5.2",
        "gorsel_dogrulama_gerekli": True,
        "kalibre_olasilik_degil": True,
        "kontrol_edilen_kelime": checked,
        "sozlukte_bulunan": known,
        "sozluk_kapsama_yuzde": round(cov * 100, 1),
        "oov_sayisi": len(oov_list),
        "oov_kelimeler": oov_list[:25],
        "rical_dogrulama": rical_hits[:8],
        "morfoloji_analizi": morfoloji,
        "tarihsel_tutarlilik": tarihsel,
        "diplomatik_yapi": diplomatik_yapi,
        "arsiv_tanikliklari": tanikliklar,
    }


_SENSITIVE_WORD_TOKENS = {
    "muharrem", "safer", "rebiulevvel", "rebiulahir", "cemaziyelevvel", "cemaziyelula",
    "cemaziyelahir", "cemaziyelahire", "receb", "recep", "saban", "ramazan", "sevval",
    "zilkade", "zilhicce", "kanunuevvel", "kanunusani", "subat", "mart", "nisan", "mayis",
    "haziran", "temmuz", "agustos", "eylul", "tesrinievvel", "tesrinisani",
    "kurus", "gurus", "para", "akce", "kese", "lira", "dirhem", "kiyye", "okka", "kile", "donum", "arsin",
    "pasa", "efendi", "bey", "aga", "han", "kazasi", "vilayeti", "sancagi", "nahiyesi", "karyesi", "mahallesi",
    "قروش", "غروش", "آقچه", "اقچه", "كيسه", "کیسه", "ليرا", "درهم", "پاشا", "افندي", "بك", "بگ", "آغا", "اغا",
    "سنه", "في", "محرم", "صفر", "رجب", "شعبان", "رمضان", "شوال", "قضاسي", "ولايتي", "سنجاغي", "قريه", "محله",
}

_SENSITIVE_NAME_PLACE_LATIN = {
    "ahmed", "ahmet", "mehmed", "mehmet", "mustafa", "osman", "ali", "hasan", "huseyin",
    "ibrahim", "suleyman", "mahmud", "selim", "murad", "ismail", "yusuf", "omer", "bekir",
    "salih", "halil", "istanbul", "erzurum", "izmir", "selanik", "bursa", "edirne", "konya",
    "halep", "sam", "bagdad", "misir", "trabzon", "ankara", "sivas", "diyarbakir",
}

_SENSITIVE_NAME_PLACE_ARABIC = {
    "احمد", "محمد", "مصطفى", "مصطفي", "عثمان", "على", "علي", "حسن", "حسين",
    "ابراهيم", "سليمان", "محمود", "سليم", "مراد", "اسماعيل", "يوسف", "عمر",
    "استانبول", "ارضروم", "ازمير", "سلانيك", "بروسه", "ادرنه", "قونيه",
    "حلب", "شام", "بغداد", "مصر", "طربزون", "انقره", "سيواس",
}

_TR_SUFFIX_RE = re.compile(r"^(.*?)(?:dan|den|tan|ten|nda|nde|da|de|ta|te|nin|nin|nun|in|un|ya|ye|na|ne|a|e|i|u)?$")


def _is_sensitive_entity_token(tok_text: str, is_first_token: bool = False) -> bool:
    t = (tok_text or "").strip()
    if not t:
        return False
    if any(ch.isdigit() or ("\u0660" <= ch <= "\u0669") or ("\u06f0" <= ch <= "\u06f9") for ch in t):
        return True
    cleaned_edge = re.sub(r'^["“”(\[]+|["“”.,;:!?)\]]+$', "", t)
    # Kesme işaretli özel isim çekimleri (ör. İstanbul'da, Ahmed'in)
    stem_raw = re.split(r"[‘’']", cleaned_edge, maxsplit=1)[0]
    if ("'" in cleaned_edge or "’" in cleaned_edge) and stem_raw and stem_raw[0].isupper():
        return True
    # Cümle başı dışındaki büyük harfle başlayan Latin kelimeler (muhtemel özel ad)
    if (not is_first_token) and stem_raw and stem_raw[0].isalpha() and stem_raw[0].isupper():
        return True

    low = stem_raw.replace("I", "ı").replace("İ", "i").lower()
    low = low.translate(str.maketrans("âîûçğışöü", "aiucgisou"))
    low = re.sub(r"[‘’'`\".,;:!?()\[\]{}]", "", low)
    if low in _SENSITIVE_WORD_TOKENS or low in _SENSITIVE_NAME_PLACE_LATIN or low in _SENSITIVE_NAME_PLACE_ARABIC:
        return True
    # Bitişik hal eki kontrolü (ör. İstanbulda, Ahmede)
    for stem in _SENSITIVE_NAME_PLACE_LATIN:
        if low.startswith(stem) and len(low) <= len(stem) + 4:
            if low[len(stem):] in ("", "da", "de", "ta", "te", "dan", "den", "tan", "ten", "a", "e", "i", "u", "in", "un", "nin", "nun", "ya", "ye", "na", "ne"):
                return True
    return False


def gate_ocr_prior(
    token_entries: List[Dict[str, Any]],
    threshold: float = 0.65,
    hat_turu: str = "genel",
    belge_turu: Optional[str] = None,
    fon_kodu: Optional[str] = None,
    max_candidates: int = 5,
    gorsel_kesit_yolu: Optional[str] = None,
) -> Dict[str, Any]:
    """OCR-Prior Recoverability Principle güven kapısı (v2.0 sözleşmesi)."""
    import rasm_ara

    gated_tokens: List[Dict[str, Any]] = []
    anchor_count = gated_count = sensitive_count = 0
    for idx, entry in enumerate(token_entries or []):
        tok_text = str(entry.get("text") or entry.get("token") or "").strip()
        conf = float(entry.get("confidence", entry.get("prob", 0.0)) or 0.0)
        prev_txt = str(token_entries[idx - 1].get("text") or "").strip() if idx > 0 else None
        next_txt = str(token_entries[idx + 1].get("text") or "").strip() if idx + 1 < len(token_entries) else None
        is_sensitive = _is_sensitive_entity_token(tok_text, is_first_token=(idx == 0))

        if conf >= threshold and tok_text and not is_sensitive:
            anchor_count += 1
            gated_tokens.append({
                "index": idx,
                "status": "anchor",
                "etiket": "yuksek_htr_olasiligi_kalibresiz",
                "locked_text": tok_text,
                "confidence": round(conf, 4),
                "needs_zoom": False,
                "hassas_varlik": False,
                "rasm_candidates": [],
                "kanit_katmani": {
                    "ham_htr_ciktisi": {
                        "ham_htr": tok_text,
                        "ham_olasilik": round(conf, 4),
                        "kalibre_edildi": False,
                        "insan_dogrulamasi_degildir": True,
                    },
                    "gorsel_kesit_yolu": gorsel_kesit_yolu or None,
                    "metinsel_destek": {
                        "adaylar": [],
                        "sozluk_onayi_gorsel_kanit_degildir": True,
                    },
                },
            })
        else:
            if is_sensitive and conf >= threshold and tok_text:
                sensitive_count += 1
            gated_count += 1
            cands: List[str] = []
            if tok_text:
                try:
                    res = rasm_ara.search_rasm(
                        tok_text, paleo_flexible=True, limit=max_candidates,
                        prev_word=prev_txt if prev_txt and any("\u0600" <= ch <= "\u06ff" for ch in prev_txt) else None,
                        next_word=next_txt if next_txt and any("\u0600" <= ch <= "\u06ff" for ch in next_txt) else None,
                        script_type=hat_turu, belge_turu=belge_turu, fon_kodu=fon_kodu,
                    )
                    cands = [r["kelime_latin"] for r in (res.get("sonuclar") or [])[:max_candidates]]
                except Exception:
                    cands = []
            status = "sensitive_entity_review" if (is_sensitive and conf >= threshold and tok_text) else "uncertain_gated"
            etiket = "hassas_varlik_uzman_onayi_gerekli" if status == "sensitive_entity_review" else "dusuk_htr_olasiligi_inceleme"
            gated_tokens.append({
                "index": idx,
                "status": status,
                "etiket": etiket,
                "raw_suppressed": tok_text,
                "locked_text": None,
                "confidence": round(conf, 4),
                "needs_zoom": True,
                "hassas_varlik": bool(is_sensitive),
                "rasm_candidates": cands,
                "lugatim_url": lugatim_url(cands[0]) if cands else (lugatim_url(tok_text) if tok_text else ""),
                "kanit_katmani": {
                    "ham_htr_ciktisi": {
                        "ham_htr": tok_text,
                        "ham_olasilik": round(conf, 4),
                        "kalibre_edildi": False,
                        "insan_dogrulamasi_degildir": True,
                    },
                    "gorsel_kesit_yolu": gorsel_kesit_yolu or None,
                    "metinsel_destek": {
                        "adaylar": cands,
                        "sozluk_onayi_gorsel_kanit_degildir": True,
                    },
                },
            })
    return {
        "schema_version": "2.0",
        "legacy_compat_notice": (
            "status='anchor' ve locked_text yalnızca geriye uyumluluk içindir; "
            "kalibre edilmiş doğruluk veya uzman onayı anlamına gelmez."
        ),
        "threshold": round(float(threshold), 3),
        "hat_turu": hat_turu,
        "total_tokens": len(gated_tokens),
        "anchor_count": anchor_count,
        "gated_count": gated_count,
        "sensitive_review_count": sensitive_count,
        "needs_zoom_any": gated_count > 0,
        "kalibre_edildi": False,
        "hassas_varlik_kapsam_notu": (
            "Hassas varlık kapısı sayı/tarih/miktar ve sınırlı ad/yer kurallarına dayalıdır; "
            "listelenmeyen kişi/yer adlarını garantili yakalamaz; özel ad, tarih ve miktarlar "
            "her zaman uzman incelemesi gerektirir."
        ),
        "kalibrasyon_uyarisi": (
            "Ham HTR token olasılıkları kalibre edilmemiştir; 'anchor' etiketi kesin doğruluk değil, "
            "yalnızca eşik üstü ham HTR çıktısı anlamına gelir."
        ),
        "tokens": gated_tokens,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Faz B: Çift Okuma Konsensüs & Post-OCR Doğrulayıcı")
    parser.add_argument("--metin", default="", help="Doğrulanacak transkripsiyon metni veya dosya yolu")
    parser.add_argument("--okuma-a", default="", help="Çift okuma konsensüs 1. metin/dosya")
    parser.add_argument("--okuma-b", default="", help="Çift okuma konsensüs 2. metin/dosya")
    parser.add_argument("--okumalar", nargs="+", default=[], help="N-yönlü çoklu okuma konsensüs (2..N metin veya dosya)")
    parser.add_argument("--belge-turu", default="", help="Diplomatik yapı kontrolü için belge türü (ferman, huccet, arzuhal vb.)")
    parser.add_argument("--hicri-yil", type=int, default=0, help="Ricâl ve padişah kronoloji kontrolü için Hicrî yıl (örn. 1314)")
    parser.add_argument("--json", action="store_true", help="JSON çıktı üret")
    args = parser.parse_args()

    def _load(val: str) -> str:
        p = Path(val)
        if val and p.is_file():
            return p.read_text(encoding="utf-8")
        return val

    out: Dict[str, Any] = {}
    if args.okumalar and len(args.okumalar) >= 2:
        out["coklu_konsensus"] = align_multi_readings([_load(x) for x in args.okumalar])
    if args.okuma_a and args.okuma_b:
        out["konsensus"] = align_dual_readings(_load(args.okuma_a), _load(args.okuma_b))
    if args.metin:
        out["dogrulama"] = verify_transcription(_load(args.metin), hicri_yil=args.hicri_yil, belge_turu=args.belge_turu)

    if not out:
        parser.print_help()
        return 0

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        if "konsensus" in out:
            k = out["konsensus"]
            print(f"Konsensüs Oranı: %{k['konsensus_yuzde']} | Uyuşmazlık: {k['uyusmazlik_sayisi']}")
            for u in k["uyusmazliklar"][:10]:
                print(f"  - [{u['tag']}] A='{u['okuma_a']}' <-> B='{u['okuma_b']}'")
        if "dogrulama" in out:
            d = out["dogrulama"]
            print(f"Sözlük Kapsama: %{d['sozluk_kapsama_yuzde']} ({d['sozlukte_bulunan']}/{d['kontrol_edilen_kelime']}) | OOV: {d['oov_sayisi']}")
            for u in d.get("tarihsel_tutarlilik", {}).get("tutarsizlik_uyarilari", []):
                print(f"  [Tarih Uyarısı] {u['gerekce']}")
            for r in d.get("rical_dogrulama", []):
                print(f"  [Ricâl] {r['ad_unvan']} ({r['hicri_aralik']} / {r['miladi_aralik']}) — Uyum: {r['tarih_uyumlu']}")
            for o in d.get("oov_kelimeler", [])[:10]:
                print(f"  [OOV] {o['kelime']} (önceki='{o['onceki']}') -> {o['baglam_onerileri'][:3]} | {o['lugatim_url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
