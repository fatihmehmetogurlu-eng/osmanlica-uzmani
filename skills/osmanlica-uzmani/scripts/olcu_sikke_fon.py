#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BOA Fon Kodu, Resmî Elkâb / Rütbe Cetveli ve Osmanlı Ölçü, Tartı, Sikke Dönüştürücü
(olcu_sikke_fon.py)

Tamamen deterministik ve sıfır bağımlılıklıdır.
Kullanım:
  python3 olcu_sikke_fon.py --fon "ŞD.02636.00003.005"
  python3 olcu_sikke_fon.py --olcu "boyu 27, eni 13 arşın, 50 kıyye yağ ve 3 kese akçe"
  python3 olcu_sikke_fon.py --elkab "Devletlü Atûfetlü Efendim Hazretleri"
"""

from __future__ import annotations

import argparse
import json
import re
from typing import Dict, List

BOA_FONLAR: Dict[str, Dict[str, str]] = {
    "BEO": {
        "ad": "Bâb-ı Âlî Evrâk Odası",
        "kurum": "Sadâret (Başbakanlık)",
        "donem": "1892–1922",
        "aciklama": "Sadâret'e gelen ve nezâretlere/vilâyetlere havale edilen merkezî evrak kayıt fonu.",
    },
    "ŞD": {
        "ad": "Şûrâ-yı Devlet (Danıştay)",
        "kurum": "Şûrâ-yı Devlet",
        "donem": "1868–1922",
        "aciklama": "Kanun, nizamname, idari ihtilaf, inşaat/kilise/imar izinleri ve mazbata dosyaları.",
    },
    "SD": {
        "ad": "Şûrâ-yı Devlet (Danıştay)",
        "kurum": "Şûrâ-yı Devlet",
        "donem": "1868–1922",
        "aciklama": "Kanun, nizamname, idari ihtilaf, inşaat/kilise/imar izinleri ve mazbata dosyaları.",
    },
    "DH.MKT": {
        "ad": "Dâhiliye Nezâreti Mektûbî Kalemi",
        "kurum": "Dâhiliye Nezâreti (İçişleri)",
        "donem": "1880–1910",
        "aciklama": "Taşra yazışmaları, asayiş, tayin, nüfus ve mahallî idare evrakı.",
    },
    "DH.İD": {
        "ad": "Dâhiliye Nezâreti İdâre Kısmı",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1910–1914",
        "aciklama": "İdari işler, belediye ve vilâyet teşkilatı yazışmaları.",
    },
    "DH.ŞFR": {
        "ad": "Dâhiliye Nezâreti Şifre Kalemi",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1885–1922",
        "aciklama": "Merkez ile taşra arasındaki şifreli telgraf ve yazışmalar.",
    },
    "DH.TMIK": {
        "ad": "Dâhiliye Tesrî-i Muâmelât ve Islâhât Komisyonu",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1896–1909",
        "aciklama": "Taşra ıslahatı ve muamele hızlandırma yazışmaları.",
    },
    "İ.DH": {
        "ad": "İrâde — Dâhiliye",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1839–1892",
        "aciklama": "Dâhiliye konularında sâdır olan Padişah irâdeleri.",
    },
    "İ.HUS": {
        "ad": "İrâde — Husûsî",
        "kurum": "Mâbeyn-i Hümâyûn",
        "donem": "1892–1916",
        "aciklama": "Özel ve doğrudan Padişah onayından geçen husûsî irâdeler.",
    },
    "İ.ŞD": {
        "ad": "İrâde — Şûrâ-yı Devlet",
        "kurum": "Şûrâ-yı Devlet / Mâbeyn",
        "donem": "1868–1892",
        "aciklama": "Şûrâ-yı Devlet mazbataları üzerine çıkan irâdeler.",
    },
    "İ.MSM": {
        "ad": "İrâde — Mesâil-i Mühimme",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1840–1854",
        "aciklama": "Önemli devlet meseleleri hakkında irâdeler.",
    },
    "A.MKT.MHM": {
        "ad": "Sadâret Mektûbî Kalemi Mühimme Odası",
        "kurum": "Sadâret",
        "donem": "1844–1892",
        "aciklama": "Önemli devlet işlerine dair sadâret yazışmaları.",
    },
    "A.MKT.NZD": {
        "ad": "Sadâret Mektûbî Nezâret ve Devâir",
        "kurum": "Sadâret",
        "donem": "1849–1862",
        "aciklama": "Sadâret ile nezâretler ve daireler arasındaki yazışmalar.",
    },
    "A.MKT.UM": {
        "ad": "Sadâret Mektûbî Umûm Vilâyât",
        "kurum": "Sadâret",
        "donem": "1849–1862",
        "aciklama": "Taşra vilâyetleri ve eyâletlere gönderilen genel yazışmalar.",
    },
    "A.DVNS.MHM": {
        "ad": "Dîvân-ı Hümâyûn Mühimme Defterleri",
        "kurum": "Dîvân-ı Hümâyûn",
        "donem": "1553–1915",
        "aciklama": "Padişah fermân ve hükümlerinin suretlerinin kaydedildiği ana defter serisi.",
    },
    "Y.PRK": {
        "ad": "Yıldız Perâkende Evrâkı",
        "kurum": "Yıldız Sarayı / II. Abdülhamid",
        "donem": "1876–1909",
        "aciklama": "Yıldız Sarayı'na sunulan jurnal, lâyiha ve muhtelif perakende evrak.",
    },
    "Y.EE": {
        "ad": "Yıldız Esas Evrâkı",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "II. Abdülhamid döneminin siyasi, askerî ve diplomatik temel dosyaları.",
    },
    "Y.MTV": {
        "ad": "Yıldız Mütenevvî Marûzât",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Saraya sunulan çeşitli konulara dair maruzatlar.",
    },
    "TT.d": {
        "ad": "Tapu Tahrir Defterleri",
        "kurum": "Defterhâne-i Âmire",
        "donem": "1431–1600+",
        "aciklama": "Köy, mezraa, nüfus (hâne/mücerred/bennâk) ve vergi gelirlerini Siyâkat ile kaydeden defterler.",
    },
    "MAD.d": {
        "ad": "Mâliyeden Müdevver Defterler",
        "kurum": "Mâliye Nezâreti / Hazîne-i Âmire",
        "donem": "1445–1922",
        "aciklama": "Mukataa, cizye, ulûfe, mevâcib ve hazine muhasebe defterleri.",
    },
    "EV": {
        "ad": "Evkâf-ı Hümâyûn Nezâreti",
        "kurum": "Evkâf Nezâreti",
        "donem": "1826–1922",
        "aciklama": "Vakıf muhasebeleri, vakfiye ve tamir kayıtları.",
    },
    "MF.MKT": {
        "ad": "Maârif Nezâreti Mektûbî Kalemi",
        "kurum": "Maârif-i Umûmiye Nezâreti",
        "donem": "1872–1922",
        "aciklama": "Mektep, medrese, muallim ve eğitim işleri yazışmaları.",
    },
    "HR.SYS": {
        "ad": "Hâriciye Nezâreti Siyâsî",
        "kurum": "Hâriciye Nezâreti",
        "donem": "1840–1922",
        "aciklama": "Dış politika, antlaşma ve konsolosluk yazışmaları.",
    },
    "HAT": {
        "ad": "Hatt-ı Hümâyûn Tasnifi",
        "kurum": "Sadâret / Padişah",
        "donem": "1730–1839",
        "aciklama": "Padişahın bizzat kendi el yazısıyla yazdığı hatt-ı hümâyûnlar (ağırlıkla III. Selim & II. Mahmud).",
    },
    "C.DH": {
        "ad": "Cevdet — Dâhiliye",
        "kurum": "Cevdet Tasnifi",
        "donem": "1500–1839",
        "aciklama": "Muallim Cevdet tasnifindeki klasik dönem içişleri belgeleri.",
    },
    "C.ML": {
        "ad": "Cevdet — Mâliye",
        "kurum": "Cevdet Tasnifi",
        "donem": "1500–1839",
        "aciklama": "Cevdet tasnifindeki vergi, mukataa ve hazine belgeleri.",
    },
    "C.EV": {
        "ad": "Cevdet — Evkâf",
        "kurum": "Cevdet Tasnifi",
        "donem": "1500–1839",
        "aciklama": "Cevdet tasnifindeki vakıf ve hayrat belgeleri.",
    },
    "ML.VRD": {
        "ad": "Mâliye Vâridât Muhasebesi",
        "kurum": "Mâliye Nezâreti",
        "donem": "1839–1910",
        "aciklama": "Gelir, temettüât ve aşar muhasebe kayıtları.",
    },
    "TSMA": {
        "ad": "Topkapı Sarayı Müzesi Arşivi",
        "kurum": "Topkapı Sarayı",
        "donem": "1400–1900",
        "aciklama": "Saray-ı Hümâyûn'a ait erken ve klasik dönem belgeleri.",
    },
}

ELKAB_RESMIYYE: List[Dict[str, str]] = [
    {"anahtar": "fehâmetlü", "sinif": "Mülkiye / Sadrazamlık", "unvan": "Fehâmetlü Devletlü (Sadrazam / Eski Sadrazamlar)"},
    {"anahtar": "devletlü", "sinif": "Mülkiye / Seyfiye (Üst)", "unvan": "Devletlü (Vezir, Müşîr, Nâzır ve Bâlâ/Ulyâ Rütbesi)"},
    {"anahtar": "atûfetlü", "sinif": "Mülkiye (Üst)", "unvan": "Atûfetlü (Rütbe-i Bâlâ ve Mâbeyn Müşîri)"},
    {"anahtar": "semâhatlü", "sinif": "İlmiye (En Üst)", "unvan": "Semâhatlü (Şeyhülislâm)"},
    {"anahtar": "fazîletlü", "sinif": "İlmiye", "unvan": "Fazîletlü (Kadı, Müftü, Müderris, Ulemâ)"},
    {"anahtar": "saâdetlü", "sinif": "Mülkiye / Askeriye", "unvan": "Saâdetlü (Ûlâ sınıf-ı evveli/sânîsi, Ferîk, Mîrlivâ)"},
    {"anahtar": "izzetlü", "sinif": "Mülkiye / Askeriye", "unvan": "İzzetlü (Mîralay, Mütemâyiz, Mutasarrıf/Kaimmakam)"},
    {"anahtar": "rif'atlü", "sinif": "Mülkiye / Askeriye", "unvan": "Rif'atlü (Sânîye sınıf-ı sânîsi, Kolağası, Binbaşı)"},
    {"anahtar": "fütüvvetlü", "sinif": "Mülkiye / Askeriye", "unvan": "Fütüvvetlü (Sâlise, Yüzbaşı, Kâtib)"},
    {"anahtar": "hürmetlü", "sinif": "Askeriye / Esnaf", "unvan": "Hürmetlü / Mülâzım / Küçük Rütbeli Memur"},
    {"anahtar": "hamiyyetlü", "sinif": "Aşîret / Yerel", "unvan": "Hamiyyetlü (Yerel Eşraf, Müdîr, Ağalar)"},
    {"anahtar": "utûfetlü", "sinif": "Mülkiye (Üst)", "unvan": "Atûfetlü (Rütbe-i Bâlâ)"},
    {"anahtar": "şevketlü", "sinif": "Saltanat", "unvan": "Şevketlü / Azametlü (Pâdişâh-ı İslâm)"},
    {"anahtar": "dâ'î", "sinif": "İlmiye İmza Rumuzu", "unvan": "ed-Dâ'î (İlmiye sınıfı imza üstü tevazu ibaresi)"},
    {"anahtar": "çâker", "sinif": "Mülkiye İmza Rumuzu", "unvan": "Çâker-i Kemîneleri (Astın üste arz/tevazu ibaresi)"},
]

UNIT_DEFS = [
    (r"(mimârî|mimarî|mimari)\s+arşın|zir[âa]-i\s+mim[âa]r[îi]", 0.758, "m", "Mimârî Arşın / Zirâ-i Mimârî (0.758 m)"),
    (r"(çarşı|endâze)\s+arşın", 0.68, "m", "Çarşı Arşını / Endâze (0.68 m)"),
    (r"\b(arşın|arsin|zir[âa])\b", 0.758, "m", "Arşın (Mimârî varsayılan 0.758 m; çarşı ise 0.68 m)"),
    (r"\b(dönüm|donum|cerîb)\b", 919.3, "m²", "Dönüm (Klasik Osmanlı 919.3 m²)"),
    (r"\b(kıyye|kiyye|okka)\b", 1.282945, "kg", "Kıyye / Okka (400 dirhem = 1.2829 kg)"),
    (r"\b(dirhem)\b", 3.20736, "g", "Dirhem (3.207 g)"),
    (r"\b(kantar)\b", 56.44958, "kg", "Kantar (44 okka = 56.45 kg)"),
    (r"\b(batman)\b", 7.69767, "kg", "Batman (İstanbul 6 okka = 7.70 kg)"),
    (r"\b(kile|kîle)\b", 25.659, "kg (buğday/arpa)", "İstanbul Kilesi (~25.66 kg tahıl / ~37 L)"),
    (r"\b(şinik)\b", 6.415, "kg (buğday/arpa)", "Şinik (1/4 İstanbul kilesi ≈ 6.41 kg)"),
    (r"\b(kîse|kese)\b", 500.0, "kuruş (60.000 akçe; klasik 50.000 akçe)", "Kîse / Kese (500 kuruş)"),
    (r"\b(yük)\b", 100000.0, "akçe", "Yük (100.000 akçe)"),
    (r"\b(guruş|kuruş|kurus)\b", 120.0, "akçe (40 pâre)", "Kuruş / Guruş (120 akçe = 40 para)"),
    (r"\b(pâre|para)\b", 3.0, "akçe", "Pâre / Para (3 akçe = 1/40 kuruş)"),
]


def resolve_boa_fon(text_or_filename: str) -> List[Dict[str, str]]:
    if not text_or_filename:
        return []
    upper = text_or_filename.upper()
    # Türkçe karakter normalizasyonu için varyant ekle
    norm = upper.replace("İ", "İ").replace("ŞD", "ŞD")
    hits = []
    seen = set()
    # Önce uzun noktalı fon kodlarını tara (A.MKT.MHM gibi)
    for code in sorted(BOA_FONLAR.keys(), key=len, reverse=True):
        pat = r"(?<![A-ZÇĞİÖŞÜ])" + re.escape(code) + r"(?![A-ZÇĞİÖŞÜ])"
        if re.search(pat, norm):
            info = BOA_FONLAR[code]
            if info["ad"] not in seen:
                seen.add(info["ad"])
                hits.append({"fon_kodu": code, **info})
    return hits


def resolve_elkab(text: str) -> List[Dict[str, str]]:
    if not text:
        return []
    low = text.lower()
    # Şapka/kesme yumuşatma ile de eşleştir
    low_plain = (
        low.replace("â", "a")
        .replace("î", "i")
        .replace("û", "u")
        .replace("ê", "e")
        .replace("’", "'")
        .replace("‘", "'")
    )
    hits = []
    seen = set()
    for item in ELKAB_RESMIYYE:
        k = item["anahtar"]
        kp = k.replace("â", "a").replace("î", "i").replace("û", "u")
        if k in low or kp in low_plain:
            if item["unvan"] not in seen:
                seen.add(item["unvan"])
                hits.append(item)
    return hits


def convert_ottoman_units(text: str) -> List[Dict[str, object]]:
    """Metindeki sayı + Osmanlı ölçü/tartı/sikke ibarelerini yakalayıp metrik/mali karşılığını döndürür."""
    if not text:
        return []
    low = text.lower()
    results = []
    seen = set()
    # 'boyu 27, eni 13 arşın' veya '50 kıyye' gibi kalıpları yakala
    for unit_pat, factor, target_unit, label in UNIT_DEFS:
        for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(?:adet\s+)?(?:" + unit_pat + r")", low):
            raw_num = m.group(1).replace(",", ".")
            try:
                val = float(raw_num)
            except ValueError:
                continue
            key = (val, label)
            if key in seen:
                continue
            seen.add(key)
            conv = round(val * factor, 3)
            results.append({
                "ifade": m.group(0),
                "miktar": val,
                "birim_aciklama": label,
                "karsilik": conv,
                "hedef_birim": target_unit,
                "ozet": f"{m.group(0)} ≈ {conv:g} {target_unit}",
            })
        # Yalnızca birim adı geçip yanında sayı yoksa bilgilendirme ekleme? Hayır, sadece tekil eşleşmelerde ekleyelim
        if not results and re.search(unit_pat, low):
            pass
    return results


def analyze_fon_elkab_units(text_or_filename: str) -> dict:
    return {
        "fonlar": resolve_boa_fon(text_or_filename),
        "elkab": resolve_elkab(text_or_filename),
        "olcu_sikke": convert_ottoman_units(text_or_filename),
    }


def main():
    parser = argparse.ArgumentParser(description="BOA Fon Kodu, Elkâb-ı Resmiyye ve Osmanlı Ölçü/Tartı/Sikke Çözücü")
    parser.add_argument("--fon", default="", help="BOA fon kodu veya dosya adı (örn: 'ŞD.02636.00003.005')")
    parser.add_argument("--elkab", default="", help="Elkâb veya hitap ibaresi")
    parser.add_argument("--olcu", default="", help="Ölçü/tartı/sikke içeren metin")
    parser.add_argument("--metin", default="", help="Hepsini birden analiz et")
    parser.add_argument("--json", action="store_true", help="JSON çıktısı")
    args = parser.parse_args()

    out = {}
    if args.metin:
        out = analyze_fon_elkab_units(args.metin)
    else:
        if args.fon:
            out["fonlar"] = resolve_boa_fon(args.fon)
        if args.elkab:
            out["elkab"] = resolve_elkab(args.elkab)
        if args.olcu:
            out["olcu_sikke"] = convert_ottoman_units(args.olcu)

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    print("=" * 68)
    print("🏛️  BOA FON KODU, ELKÂB VE OSMANLI ÖLÇÜ/SİKKE ÇÖZÜCÜ")
    print("=" * 68)
    for f in out.get("fonlar", []):
        print(f"• FON [{f['fon_kodu']}]: {f['ad']} ({f['kurum']}, {f['donem']})")
        print(f"  {f['aciklama']}")
    for e in out.get("elkab", []):
        print(f"• ELKÂB [{e['sinif']}]: {e['unvan']}")
    for u in out.get("olcu_sikke", []):
        print(f"• ÖLÇÜ/SİKKE: {u['ozet']} — {u['birim_aciklama']}")
    if not any(out.values()):
        print("Eşleşen fon kodu, elkâb veya sayısal ölçü birimi bulunamadı.")


if __name__ == "__main__":
    main()
