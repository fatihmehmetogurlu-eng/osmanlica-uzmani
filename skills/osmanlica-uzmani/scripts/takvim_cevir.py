#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlı Tarih ve Takvim Çevirme Aracı (takvim_cevir.py v3)
Hicrî, Rûmî (Maliye) ve Milâdî (Gregoryen) takvimleri arasında iki yönlü kesin dönüşüm
ve Hicrî-Rûmî çapraz tarih doğrulaması yapar.

Kullanım:
  python3 takvim_cevir.py --hicri 1327-03-12
  python3 takvim_cevir.py --hicri "12 Rebîülevvel 1327"
  python3 takvim_cevir.py --rumi "19 Kânûn-ı Evvel 1301"
  python3 takvim_cevir.py --hicri "25 Şevvâl 311" --rumi "19 Nisan 310"
  python3 takvim_cevir.py --miladi 1909-04-03
  python3 takvim_cevir.py --metin "Fî 15 Ramazân sene 1318 tarihinde tanzim kılınmışdır"
"""

import argparse
import datetime
import json
import math
import re
import sys

# Doğu Arap / Osmanlı Rakamları -> Batı Rakamları
ARABIC_DIGITS_MAP = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

# Hicrî Aylar ve Osmanlıca Kısaltmaları (Hurûf-ı Muazzama / Rumûz)
HICRI_AYLAR = [
    {"no": 1, "isim": "Muharrem", "osmanlica": "محرم", "rumuz": "م", "gun": 30},
    {"no": 2, "isim": "Safer", "osmanlica": "صفر", "rumuz": "ص", "gun": 29},
    {"no": 3, "isim": "Rebîülevvel", "osmanlica": "ربيع الاول", "rumuz": "ر", "gun": 30},
    {"no": 4, "isim": "Rebîülâhir", "osmanlica": "ربيع الآخر", "rumuz": "را", "gun": 29},
    {"no": 5, "isim": "Cemâziyelevvel", "osmanlica": "جمادى الاولى", "rumuz": "ج", "gun": 30},
    {"no": 6, "isim": "Cemâziyelâhir", "osmanlica": "جمادى الآخرة", "rumuz": "جا", "gun": 29},
    {"no": 7, "isim": "Receb", "osmanlica": "رجب", "rumuz": "ب", "gun": 30},
    {"no": 8, "isim": "Şa'bân", "osmanlica": "شعبان", "rumuz": "ش", "gun": 29},
    {"no": 9, "isim": "Ramazân", "osmanlica": "رمضان", "rumuz": "ن", "gun": 30},
    {"no": 10, "isim": "Şevvâl", "osmanlica": "شوال", "rumuz": "ل", "gun": 29},
    {"no": 11, "isim": "Zilka'de", "osmanlica": "ذو القعدة", "rumuz": "ذا", "gun": 30},
    {"no": 12, "isim": "Zilhicce", "osmanlica": "ذو الحجة", "rumuz": "ذ", "gun": 29},
]

# Rûmî Aylar (Mali Takvim - 1 Mart yılbaşı)
RUMI_AYLAR = [
    {"no": 1, "isim": "Mart", "osmanlica": "مارت", "gun": 31},
    {"no": 2, "isim": "Nisan", "osmanlica": "نيسان", "gun": 30},
    {"no": 3, "isim": "Mayıs", "osmanlica": "مايس", "gun": 31},
    {"no": 4, "isim": "Haziran", "osmanlica": "حزيران", "gun": 30},
    {"no": 5, "isim": "Temmuz", "osmanlica": "تموز", "gun": 31},
    {"no": 6, "isim": "Ağustos", "osmanlica": "اغستوس", "gun": 31},
    {"no": 7, "isim": "Eylül", "osmanlica": "ايلول", "gun": 30},
    {"no": 8, "isim": "Teşrînievvel", "osmanlica": "تشرين اول", "gun": 31},
    {"no": 9, "isim": "Teşrînisânî", "osmanlica": "تشرين ثانی", "gun": 30},
    {"no": 10, "isim": "Kânûnıevvel", "osmanlica": "كانون اول", "gun": 31},
    {"no": 11, "isim": "Kânûnısânî", "osmanlica": "كانون ثانی", "gun": 31},
    {"no": 12, "isim": "Şubat", "osmanlica": "شباط", "gun": 28},
]

MILADI_AYLAR = [
    "", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"
]

GUN_ISIMLERI = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]

# Uzundan kısaya sıralı ay eşleştirme tabloları (normalize edilmiş biçimler)
HICRI_ALIASES_ORDERED = [
    ("cemaziyelahir", 6), ("cemaziyel ahir", 6), ("cemaziyul ahir", 6), ("cemaziyulahir", 6),
    ("cemaziyelevvel", 5), ("cemaziyel evvel", 5), ("cemaziyul evvel", 5), ("cemaziyulevvel", 5),
    ("rebiulahir", 4), ("rebiul ahir", 4), ("rebiyulahir", 4), ("rebiyul ahir", 4), ("rebiilahir", 4),
    ("rebiulevvel", 3), ("rebiul evvel", 3), ("rebiyulevvel", 3), ("rebiyul evvel", 3), ("rebiilevvel", 3),
    ("muharrem", 1), ("safer", 2), ("sefer", 2),
    ("receb", 7), ("recep", 7), ("saban", 8), ("şaban", 8),
    ("ramazan", 9), ("sevval", 10), ("şevval", 10),
    ("zilkade", 11), ("zilkaade", 11), ("zilhicce", 12),
    # Arap harfli ay adları ve rumuzlar
    ("ربيع الاخر", 4), ("ربيع الآخر", 4), ("ربيع الثانى", 4), ("ربيع الثاني", 4),
    ("ربيع الاول", 3), ("ربيع الأول", 3),
    ("جمادى الاخرة", 6), ("جمادى الاخره", 6), ("جمادى الآخرة", 6), ("جمادى الاخر", 6), ("جمادي الاخر", 6),
    ("جمادى الاولى", 5), ("جمادى الاول", 5), ("جمادي الاولى", 5), ("جمادي الاول", 5),
    ("ذو القعدة", 11), ("ذو القعده", 11), ("ذى القعده", 11), ("ذي القعدة", 11),
    ("ذو الحجة", 12), ("ذو الحجه", 12), ("ذى الحجه", 12), ("ذي الحجة", 12),
    ("محرم", 1), ("صفر", 2), ("رجب", 7), ("شعبان", 8), ("رمضان", 9), ("شوال", 10),
    ("را", 4), ("ره", 4), ("رھ", 4),
    ("جا", 6), ("جه", 6), ("جە", 6),
    ("ذا", 11), ("ذح", 12),
    ("م", 1), ("ص", 2), ("ر", 3), ("ج", 5), ("ب", 7), ("ش", 8), ("ن", 9), ("ل", 10), ("ذ", 12),
]

RUMI_ALIASES_ORDERED = [
    ("kanunisani", 11), ("kanun i sani", 11), ("kanunusani", 11), ("kanun u sani", 11),
    ("kanunievvel", 10), ("kanun i evvel", 10), ("kanunuevvel", 10), ("kanun u evvel", 10),
    ("tesrinisani", 9), ("tesrin i sani", 9), ("teşrinisani", 9), ("teşrin i sani", 9),
    ("tesrinievvel", 8), ("tesrin i evvel", 8), ("teşrinievvel", 8), ("teşrin i evvel", 8),
    ("agustos", 6), ("ağustos", 6), ("haziran", 4), ("temmuz", 5),
    ("eylul", 7), ("eylül", 7), ("nisan", 2), ("mayis", 3), ("mayıs", 3),
    ("subat", 12), ("şubat", 12), ("mart", 1),
    ("ekim", 8), ("kasim", 9), ("kasım", 9), ("aralik", 10), ("aralık", 10), ("ocak", 11),
    # Arap harfli Rûmî aylar
    ("كانون ثانى", 11), ("كانون ثاني", 11), ("كانون اول", 10), ("كانون أول", 10),
    ("تشرين ثانى", 9), ("تشرين ثاني", 9), ("تشرين اول", 8), ("تشرين أول", 8),
    ("اغستوس", 6), ("آغستوس", 6), ("حزيران", 4), ("تموز", 5),
    ("ايلول", 7), ("نيسان", 2), ("مايس", 3), ("شباط", 12), ("مارت", 1),
]


def _normalize_month_text(txt: str) -> str:
    if not txt:
        return ""
    t = txt.translate(ARABIC_DIGITS_MAP).strip().lower()
    # Arapça harekeleri ve tatwîl'i sil
    t = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", t)
    # Türkçe/transkripsiyon şapkaları ve noktalama
    rep = {
        "â": "a", "î": "i", "û": "u", "ê": "e", "ô": "o",
        "ä": "a", "ö": "o", "ü": "u", "ç": "c", "ğ": "g", "ş": "s", "ı": "i",
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
        "'": "", "’": "", "‘": "", "ʻ": "", "ʼ": "", "`": "", "-": " ", "_": " ",
    }
    for k, v in rep.items():
        t = t.replace(k, v)
    return re.sub(r"\s+", " ", t).strip()


def parse_month_name(txt, calendar_type="hicri"):
    """
    Ay adını (Latin, Arap harfli veya rumuz) uzundan kısaya eşleştirir.
    Bulunamazsa None döndürür (asla varsayılan 1/Mart döndürmez).
    """
    t = _normalize_month_text(txt)
    if not t:
        return None

    table = HICRI_ALIASES_ORDERED if calendar_type == "hicri" else RUMI_ALIASES_ORDERED

    # 1. Tam eşleşme
    for alias, num in table:
        if t == _normalize_month_text(alias):
            return num

    # 2. Çok kelimeli metin içinde kelime sınırı ile uzundan kısaya arama
    for alias, num in table:
        norm_a = _normalize_month_text(alias)
        if len(norm_a) <= 2 and re.fullmatch(r"[a-z]+", norm_a):
            continue
        pattern = r"(?:^|\s)" + re.escape(norm_a) + r"(?:$|\s)"
        if re.search(pattern, t):
            return num

    return None


def hijri_to_jdn(year, month, day):
    """Hicrî takvimi Julian Gün Sayısına (JDN) çevirir (astronomik/kuwaiti algoritması)."""
    return (
        int((11 * year + 3) / 30)
        + 354 * year
        + 30 * month
        - int((month - 1) / 2)
        + day
        + 1948440
        - 385
    )


def jdn_to_gregorian(jdn):
    """Julian Gün Sayısından Milâdî (Yıl, Ay, Gün, Haftanın Günü) hesaplar."""
    l = jdn + 68569
    n = int((4 * l) / 146097)
    l = l - int((146097 * n + 3) / 4)
    i = int((4000 * (l + 1)) / 1461001)
    l = l - int((1461 * i) / 4) + 31
    j = int((80 * l) / 2447)
    d = l - int((2447 * j) / 80)
    l = int(j / 11)
    m = j + 2 - 12 * l
    y = 100 * (n - 49) + i + l
    day_of_week = (jdn + 1) % 7  # 0=Pazar, 1=Pazartesi ...
    dow_index = (day_of_week - 1) % 7
    return y, m, d, GUN_ISIMLERI[dow_index]


def gregorian_to_jdn(year, month, day):
    """Milâdî tarihi Julian Gün Sayısına çevirir."""
    if month <= 2:
        year -= 1
        month += 12
    a = math.floor(year / 100)
    b = 2 - a + math.floor(a / 4)
    jdn = math.floor(365.25 * (year + 4716)) + math.floor(30.6001 * (month + 1)) + day + b - 1524
    return int(jdn)


def jdn_to_hijri(jdn):
    """Julian Gün Sayısından Hicrî (Yıl, Ay, Gün) hesaplar."""
    l = jdn - 1948440 + 10632
    n = int((l - 1) / 10631)
    l = l - 10631 * n + 354
    j = (int((10985 - l) / 5316)) * (int((50 * l) / 17719)) + (int(l / 5670)) * (int((43 * l) / 15238))
    l = l - (int((30 - j) / 15)) * (int((17719 * j) / 50)) - (int(j / 16)) * (int((15238 * j) / 43)) + 29
    m = int((24 * l) / 709)
    d = l - int((709 * m) / 24)
    y = 30 * n + j - 30
    return y, m, d


def rumi_to_miladi(year, month, day):
    """
    Rûmî (Osmanlı Maliye) takvimini Milâdî takvime çevirir.
    Rûmî takvim 1 Mart yılbaşına dayanır ve 1840-1917 arasında Jülyen güneş yılı esasıdır.
    1333 Rûmî (1 Mart 1917) kanunu ile 13 günlük fark kapatılmıştır.
    """
    if year > 1333 or (year == 1333 and month >= 1):
        if month <= 10:
            m_miladi = month + 2
            y_miladi = year + 584
        else:
            m_miladi = month - 10
            y_miladi = year + 585
        dt = datetime.date(y_miladi, m_miladi, day)
        dow = GUN_ISIMLERI[dt.weekday()]
        return y_miladi, m_miladi, day, dow

    if month <= 10:
        j_month = month + 2
        j_year = year + 584
    else:
        j_month = month - 10
        j_year = year + 585

    if j_month <= 2:
        j_year -= 1
        j_month += 12
    jdn = math.floor(365.25 * (j_year + 4716)) + math.floor(30.6001 * (j_month + 1)) + day - 1524
    return jdn_to_gregorian(jdn)


def _validate_calendar_date(year, month, day, calendar_type="hicri"):
    if not (1 <= month <= 12):
        raise ValueError(f"Geçersiz ay ({calendar_type}): {month}")
    if year < 1:
        raise ValueError(f"Geçersiz yıl ({calendar_type}): {year}")
    if calendar_type == "hicri":
        max_day = 30
    elif calendar_type == "miladi":
        try:
            datetime.date(year, month, day)
        except ValueError as exc:
            raise ValueError(f"Geçersiz Milâdî tarih: {year:04d}-{month:02d}-{day:02d}") from exc
        return
    elif calendar_type == "rumi":
        if year > 1333 or (year == 1333 and month >= 1):
            m_miladi = month + 2 if month <= 10 else month - 10
            y_miladi = year + 584 if month <= 10 else year + 585
            try:
                datetime.date(y_miladi, m_miladi, day)
            except ValueError as exc:
                raise ValueError(f"Geçersiz Rûmî tarih: {year}-{month}-{day}") from exc
            return
        max_day = RUMI_AYLAR[month - 1]["gun"]
        if month == 12 and (year + 585) % 4 == 0:
            max_day = 29
    else:
        max_day = 31
    if not (1 <= day <= max_day):
        raise ValueError(f"Geçersiz gün ({calendar_type}): {year}-{month}-{day} (1-{max_day})")


def parse_date_string(txt, calendar_type="hicri"):
    """
    '12 Rebîülevvel 1327', '19 Kânûn-ı Evvel 1301', '1327-03-12',
    '٦ صفر سنه ٢٨٧' veya '25 Şevvâl 311' gibi metinleri ayrıştırır.
    """
    txt = txt.translate(ARABIC_DIGITS_MAP).strip()
    # Parantez içi yüzyıl/binlik tamamlamalarını düzelt: (1)287 -> 1287
    txt = re.sub(r"\((\d)\)(\d{3})", r"\1\2", txt)

    # YYYY-MM-DD formatı
    m_iso = re.match(r"^(\d{3,4})[\-\/\.](\d{1,2})[\-\/\.](\d{1,2})$", txt)
    if m_iso:
        y_str = m_iso.group(1)
        year, month, day = int(y_str), int(m_iso.group(2)), int(m_iso.group(3))
        if len(y_str) == 3 and 200 <= year <= 399 and calendar_type in ("hicri", "rumi"):
            year += 1000
        _validate_calendar_date(year, month, day, calendar_type)
        return year, month, day

    # DD-MM-YYYY formatı
    m_dmy = re.match(r"^(\d{1,2})[\-\/\.](\d{1,2})[\-\/\.](\d{3,4})$", txt)
    if m_dmy:
        y_str = m_dmy.group(3)
        year, month, day = int(y_str), int(m_dmy.group(2)), int(m_dmy.group(1))
        if len(y_str) == 3 and 200 <= year <= 399 and calendar_type in ("hicri", "rumi"):
            year += 1000
        _validate_calendar_date(year, month, day, calendar_type)
        return year, month, day

    raw_nums = re.findall(r"\b\d+\b", txt)
    nums = [int(n) for n in raw_nums]

    day = None
    year = None
    year_str = None
    for n_str, n in zip(raw_nums, nums):
        if n >= 200:
            year = n
            year_str = n_str
        elif 1 <= n <= 31 and day is None:
            day = n

    # 3 haneli kısaltılmış Osmanlı arşiv yılları (ör. 287 -> 1287, 311 -> 1311; 0287 korunur)
    if year is not None and year_str is not None and len(year_str) == 3 and 200 <= year <= 399 and calendar_type in ("hicri", "rumi"):
        year += 1000

    # Özel gün tabirleri (Gurre, Selh, Evâil, Evâsıt, Evâhir)
    norm_all = _normalize_month_text(txt)
    if day is None:
        if "gurre" in norm_all or "غره" in norm_all:
            day = 1
        else:
            raise ValueError(f"Kesin gün belirtilmemiş veya tarih yaklaşık: '{txt}'")

    # Önce tüm metin üzerinde ay adını ara (çok kelimeli Rûmî/Hicrî aylar için kritik)
    month = None
    if calendar_type in ("hicri", "rumi"):
        month = parse_month_name(txt, calendar_type)
        if month is None:
            words = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ\u0600-\u06FF]+", txt)
            for w in words:
                if _normalize_month_text(w) not in ("fi", "sene", "tarihinde", "gunu", "mahi", "سنه", "فى", "في"):
                    m = parse_month_name(w, calendar_type)
                    if m is not None:
                        month = m
                        break
        if month is None:
            raise ValueError(f"Ay adı tanınamadı ({calendar_type}): '{txt}'")
    else:
        # Miladi metin gelirse
        for idx, m_name in enumerate(MILADI_AYLAR):
            if idx > 0 and _normalize_month_text(m_name) in norm_all:
                month = idx
                break
        if month is None:
            raise ValueError(f"Milâdî ay adı tanınamadı: '{txt}'")

    if year is None:
        if nums:
            last_str, last_val = raw_nums[-1], nums[-1]
            year = last_val + 1000 if (len(last_str) == 3 and 200 <= last_val <= 399 and calendar_type in ("hicri", "rumi")) else last_val
        else:
            raise ValueError(f"Yıl bilgisi bulunamadı: '{txt}'")

    _validate_calendar_date(year, month, day, calendar_type)
    return year, month, day


def convert_all(year, month, day, source_type="hicri"):
    """Kaynak takvimden diğer tüm takvimlere dönüşüm yapar ve detaylı rapor döner."""
    _validate_calendar_date(year, month, day, source_type)
    res = {}
    if source_type == "hicri":
        jdn = hijri_to_jdn(year, month, day)
        m_y, m_m, m_d, dow = jdn_to_gregorian(jdn)
        res["kaynak"] = f"Hicrî: {day} {HICRI_AYLAR[month-1]['isim']} {year}"
        res["jdn"] = jdn
        res["hicri"] = {"yil": year, "ay": month, "ay_adi": HICRI_AYLAR[month-1]["isim"], "gun": day, "osmanlica": HICRI_AYLAR[month-1]["osmanlica"], "rumuz": HICRI_AYLAR[month-1]["rumuz"]}
        res["miladi"] = {"yil": m_y, "ay": m_m, "ay_adi": MILADI_AYLAR[m_m], "gun": m_d, "haftanin_gunu": dow, "iso": f"{m_y:04d}-{m_m:02d}-{m_d:02d}"}
    elif source_type == "rumi":
        m_y, m_m, m_d, dow = rumi_to_miladi(year, month, day)
        jdn = gregorian_to_jdn(m_y, m_m, m_d)
        h_y, h_m, h_d = jdn_to_hijri(jdn)
        res["kaynak"] = f"Rûmî (Maliye): {day} {RUMI_AYLAR[month-1]['isim']} {year}"
        res["jdn"] = jdn
        res["rumi"] = {"yil": year, "ay": month, "ay_adi": RUMI_AYLAR[month-1]["isim"], "gun": day}
        res["miladi"] = {"yil": m_y, "ay": m_m, "ay_adi": MILADI_AYLAR[m_m], "gun": m_d, "haftanin_gunu": dow, "iso": f"{m_y:04d}-{m_m:02d}-{m_d:02d}"}
        res["hicri"] = {"yil": h_y, "ay": h_m, "ay_adi": HICRI_AYLAR[h_m-1]["isim"], "gun": h_d, "osmanlica": HICRI_AYLAR[h_m-1]["osmanlica"], "rumuz": HICRI_AYLAR[h_m-1]["rumuz"]}
    elif source_type == "miladi":
        jdn = gregorian_to_jdn(year, month, day)
        h_y, h_m, h_d = jdn_to_hijri(jdn)
        _, _, _, dow = jdn_to_gregorian(jdn)
        res["kaynak"] = f"Milâdî: {day} {MILADI_AYLAR[month]} {year}"
        res["jdn"] = jdn
        res["miladi"] = {"yil": year, "ay": month, "ay_adi": MILADI_AYLAR[month], "gun": day, "haftanin_gunu": dow, "iso": f"{year:04d}-{month:02d}-{day:02d}"}
        res["hicri"] = {"yil": h_y, "ay": h_m, "ay_adi": HICRI_AYLAR[h_m-1]["isim"], "gun": h_d, "osmanlica": HICRI_AYLAR[h_m-1]["osmanlica"], "rumuz": HICRI_AYLAR[h_m-1]["rumuz"]}

    return res


def print_report(res):
    print("=" * 60)
    print("🗓️  OSMANLI TARİH VE TAKVİM DÖNÜŞÜMÜ")
    print(f"Girdi: {res.get('kaynak')}")
    print("-" * 60)
    if "hicri" in res:
        h = res["hicri"]
        print(f"☪️  HİCRÎ TARİH    : {h['gun']} {h['ay_adi']} {h['yil']} (Kısaltma/Rumûz: {h.get('rumuz')}, Arapça: {h.get('osmanlica')})")
    if "rumi" in res:
        r = res["rumi"]
        print(f"🏛️  RÛMÎ (MALİYE)  : {r['gun']} {r['ay_adi']} {r['yil']}")
    if "miladi" in res:
        m = res["miladi"]
        print(f"🌍  MİLÂDÎ (GREG.) : {m['gun']} {m['ay_adi']} {m['yil']} {m.get('haftanin_gunu', '')} ({m['iso']})")
    print("=" * 60)


def extract_dates_from_text(text):
    """Belge transkripsiyonundaki tarih kalıplarını (çok kelimeli aylar ve 3 haneli yıllar dahil) bulur ve çevirir."""
    clean_text = text.translate(ARABIC_DIGITS_MAP)
    clean_text = re.sub(r"\((\d)\)(\d{3})", r"\1\2", clean_text)
    patterns = [
        r"(?:f[iî]\s+)?(\d{1,2})\s+([A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ\'\-\s]{3,32}?)\s+(?:sene\s+)?(\d{3,4})",
    ]
    found = []
    for pat in patterns:
        for match in re.finditer(pat, clean_text, re.IGNORECASE):
            d, m_str, y = int(match.group(1)), match.group(2).strip(), int(match.group(3))
            if 200 <= y <= 399:
                y += 1000
            m_rumi = parse_month_name(m_str, "rumi")
            m_hicri = parse_month_name(m_str, "hicri")
            if m_rumi is not None and (m_hicri is None or y < 1340):
                res = convert_all(y, m_rumi, d, "rumi")
            elif m_hicri is not None:
                res = convert_all(y, m_hicri, d, "hicri")
            else:
                continue
            res["orijinal_metin"] = match.group(0)
            found.append(res)
    return found


def main():
    parser = argparse.ArgumentParser(description="Osmanlı Tarih ve Takvim Çevirici (Hicrî, Rûmî, Milâdî)")
    parser.add_argument("--hicri", "-H", help="Hicrî tarih ('1327-03-12' veya '12 Rebîülevvel 1327')")
    parser.add_argument("--rumi", "-R", help="Rûmî tarih ('1325-07-10' veya '19 Kânûn-ı Evvel 1301')")
    parser.add_argument("--miladi", "-M", help="Milâdî tarih ('1909-04-03')")
    parser.add_argument("--metin", "-t", help="İçinde tarih geçen Osmanlıca cümle/transkripsiyon metni")
    parser.add_argument("--json", action="store_true", help="JSON formatında çıktı ver")

    args = parser.parse_args()

    try:
        # Çapraz Doğrulama Modu: Hem Hicrî hem Rûmî verilmişse
        if args.hicri and args.rumi:
            hy, hm, hd = parse_date_string(args.hicri, "hicri")
            ry, rm, rd = parse_date_string(args.rumi, "rumi")
            res_h = convert_all(hy, hm, hd, "hicri")
            res_r = convert_all(ry, rm, rd, "rumi")
            fark = abs(res_h["jdn"] - res_r["jdn"])
            if args.json:
                print(json.dumps({
                    "hicri_cozum": res_h,
                    "rumi_cozum": res_r,
                    "jdn_fark_gun": fark,
                    "uyumlu": fark <= 2,
                }, ensure_ascii=False, indent=2))
            else:
                print_report(res_h)
                print_report(res_r)
                if fark <= 2:
                    print(f"✅ ÇAPRAZ DOĞRULAMA BAŞARILI (Fark: {fark} gün — Rü'yet-i hilâl sınırları içinde)")
                else:
                    print(f"⚠️ UYARI: Hicrî ve Rûmî tarihler arasında {fark} gün fark var! Okumayı kontrol edin.")
            return

        if args.hicri:
            y, m, d = parse_date_string(args.hicri, "hicri")
            res = convert_all(y, m, d, "hicri")
            print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else "")
            if not args.json:
                print_report(res)
        elif args.rumi:
            y, m, d = parse_date_string(args.rumi, "rumi")
            res = convert_all(y, m, d, "rumi")
            if args.json:
                print(json.dumps(res, ensure_ascii=False, indent=2))
            else:
                print_report(res)
        elif args.miladi:
            y, m, d = parse_date_string(args.miladi, "miladi")
            res = convert_all(y, m, d, "miladi")
            if args.json:
                print(json.dumps(res, ensure_ascii=False, indent=2))
            else:
                print_report(res)
        elif args.metin:
            dates = extract_dates_from_text(args.metin)
            if not dates:
                print("Metin içinde bilinen bir tarih kalıbı bulunamadı.")
                sys.exit(1)
            if args.json:
                print(json.dumps(dates, ensure_ascii=False, indent=2))
            else:
                for d in dates:
                    print(f"\nTespit Edilen İbare: \"{d['orijinal_metin']}\"")
                    print_report(d)
        else:
            parser.print_help()
    except ValueError as err:
        print(f"Hata: {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
