#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlı Ebced Hesabı, Ta'miye (Eklemeli/Çıkarmalı Tarih Düşürme) ve Siyâkat/Rumûzât Aracı (ebced_hesapla.py v2)
1. Ebced-i Kebîr (Tâm Tarih), Ebced-i Menkût (Cevherî / Mücevher Tarih - Noktalı) ve Ebced-i Mühmel (Sâde Tarih - Noktasız)
2. Ta'miye (التعمية) Analizi:
   - Mısranın ilk veya son harfinin ebced değerini çıkarma/ekleme (İhrâc / İdhâl)
   - Klasik ta'miye ipuçları ("bir çıktı" -1, "iki geldi" +2 vb.) ve hedef Hicrî yıla uzaklık analizi
3. Hicrî -> Milâdî kesin yıl karşılıkları

Kullanım:
  python3 ebced_hesapla.py "عاشق اولدم" --detay
  python3 ebced_hesapla.py "بلدة طيبة" --detay
  python3 ebced_hesapla.py "پادشاهم چوق ياشا" --hedef-yil 1327
"""

import argparse
import json
import re
import sys

EBCED_TABLOSU = {
    "ا": (1, "Elif", False, "Noktasız"),
    "آ": (1, "Medli Elif", False, "Noktasız"),
    "أ": (1, "Hemzeli Elif", False, "Noktasız"),
    "إ": (1, "Hemzeli Elif (Esre)", False, "Noktasız"),
    "ء": (1, "Hemze", False, "Noktasız"),
    "ب": (2, "Be", True, "1 altta"),
    "پ": (2, "Pe (Farsî)", True, "3 altta"),
    "ج": (3, "Cim", True, "1 ortada"),
    "چ": (3, "Çim (Farsî)", True, "3 ortada"),
    "د": (4, "Dal", False, "Noktasız"),
    "ه": (5, "He", False, "Noktasız"),
    "ة": (400, "Te-i Merbûta (Vakfen 5)", True, "2 üstte"),
    "و": (6, "Vav", False, "Noktasız"),
    "ؤ": (6, "Hemzeli Vav", False, "Noktasız"),
    "ز": (7, "Ze", True, "1 üstte"),
    "ژ": (7, "Je (Farsî)", True, "3 üstte"),
    "ح": (8, "Ha", False, "Noktasız"),
    "ط": (9, "Tı", False, "Noktasız"),
    "ی": (10, "Ye (Farsî/Türkî)", False, "Noktasız/Altta 2"),
    "ي": (10, "Ye (Arabî)", True, "2 altta"),
    "ئ": (10, "Hemzeli Ye", True, "Hemzeli"),
    "ى": (10, "Elif-i Maksûre", False, "Noktasız"),
    "ك": (20, "Kef", False, "Noktasız"),
    "ک": (20, "Kef (Farsî)", False, "Noktasız"),
    "گ": (20, "Gef (Kâf-ı Fârisî)", False, "Çizgili"),
    "ڭ": (20, "Sağır Kef (Nef)", True, "3 üstte"),
    "ل": (30, "Lam", False, "Noktasız"),
    "م": (40, "Mim", False, "Noktasız"),
    "ن": (50, "Nun", True, "1 üstte"),
    "س": (60, "Sin", False, "Noktasız"),
    "ع": (70, "Ayın", False, "Noktasız"),
    "ف": (80, "Fe", True, "1 üstte"),
    "ص": (90, "Sad", False, "Noktasız"),
    "ق": (100, "Kaf", True, "2 üstte"),
    "ر": (200, "Rı", False, "Noktasız"),
    "ش": (300, "Şın", True, "3 üstte"),
    "ت": (400, "Te", True, "2 üstte"),
    "ث": (500, "Se", True, "3 üstte"),
    "خ": (600, "Hı", True, "1 üstte"),
    "ذ": (700, "Zel", True, "1 üstte"),
    "ض": (800, "Dad", True, "1 üstte"),
    "ظ": (900, "Zı", True, "1 üstte"),
    "غ": (1000, "Gayn", True, "1 üstte"),
}

ARAP_RAKAMLARI = {"٠": 0, "١": 1, "٢": 2, "٣": 3, "٤": 4, "٥": 5, "٦": 6, "٧": 7, "٨": 8, "٩": 9}


def hijri_to_miladi_approx(h_year):
    if not h_year or h_year < 1 or h_year > 1600:
        return None
    return round(h_year - (h_year / 33.0) + 622)


def hesapla_tamiye_adaylari(toplam_kebir, toplam_menkut, toplam_muhmel, harfler_detay, hedef_yil=None):
    """
    Osmanlı kitâbe ve divan edebiyatında kullanılan Ta'miye (eklemeli/çıkarmalı tarih düşürme)
    varyantlarını hesaplar.
    """
    adaylar = []

    def _ekle(ad, hicri_yil, formul):
        if 650 <= hicri_yil <= 1450:
            adaylar.append({
                "uslub": ad,
                "formul": formul,
                "hicri": hicri_yil,
                "miladi": hijri_to_miladi_approx(hicri_yil),
            })

    _ekle("Tâm Tarih (Ebced-i Kebîr)", toplam_kebir, f"{toplam_kebir}")
    _ekle("Mücevher / Cevherî Tarih (Sadece Noktalı Harfler)", toplam_menkut, f"{toplam_menkut}")
    _ekle("Mühmel / Sâde Tarih (Sadece Noktasız Harfler)", toplam_muhmel, f"{toplam_muhmel}")
    _ekle("Ta'miye: 'Bir Çıktı / Bir Eksildi' (-1)", toplam_kebir - 1, f"{toplam_kebir} - 1")
    _ekle("Ta'miye: 'Bir Geldi / Bir Ziyâde' (+1)", toplam_kebir + 1, f"{toplam_kebir} + 1")

    if harfler_detay:
        ilk = harfler_detay[0]
        son = harfler_detay[-1]
        _ekle(
            f"Ta'miye-i İhrâc (İlk Harf '{ilk['harf']}'={ilk['deger']} Çıkarıldı)",
            toplam_kebir - ilk["deger"],
            f"{toplam_kebir} - {ilk['deger']}",
        )
        _ekle(
            f"Ta'miye-i İhrâc (Son Harf '{son['harf']}'={son['deger']} Çıkarıldı)",
            toplam_kebir - son["deger"],
            f"{toplam_kebir} - {son['deger']}",
        )

    hedef_analiz = None
    if hedef_yil:
        fark_kebir = hedef_yil - toplam_kebir
        fark_menkut = hedef_yil - toplam_menkut
        fark_muhmel = hedef_yil - toplam_muhmel
        hedef_analiz = {
            "hedef_hicri": hedef_yil,
            "hedef_miladi": hijri_to_miladi_approx(hedef_yil),
            "fark_kebir": fark_kebir,
            "fark_menkut": fark_menkut,
            "fark_muhmel": fark_muhmel,
            "yorum": (
                f"Tâm tarihe {abs(fark_kebir)} {'eklenmeli (idhâl)' if fark_kebir > 0 else 'çıkarılmalı (ihrâc)'}"
                if fark_kebir != 0 else "Tâm tarih hedef yılla birebir örtüşüyor!"
            ),
        }

    return adaylar, hedef_analiz


def hesapla_ebced(metin, te_merbuta_val=400, seddeli=False, hedef_yil=None):
    harfler_detay = []
    toplam_kebir = 0
    toplam_menkut = 0
    toplam_muhmel = 0

    metin_temiz = re.sub(r"[\u064B-\u065F\u0670]", "", metin)

    rakam_toplami = 0
    for char in metin:
        if char in ARAP_RAKAMLARI:
            rakam_toplami = rakam_toplami * 10 + ARAP_RAKAMLARI[char]

    for char in metin_temiz:
        if char in (" ", "\t", "\n", "\r", "-", "،", "؛", "؟", ".", ":"):
            continue
        if char in EBCED_TABLOSU:
            deger, ad, noktali, aciklama = EBCED_TABLOSU[char]
            if char == "ة":
                deger = te_merbuta_val
            toplam_kebir += deger
            if noktali:
                toplam_menkut += deger
            else:
                toplam_muhmel += deger
            harfler_detay.append({
                "harf": char,
                "ad": ad,
                "noktali": noktali,
                "aciklama": aciklama,
                "deger": deger,
            })

    tamiye_adaylari, hedef_analiz = hesapla_tamiye_adaylari(
        toplam_kebir, toplam_menkut, toplam_muhmel, harfler_detay, hedef_yil=hedef_yil
    )

    return {
        "orijinal_metin": metin,
        "harf_sayisi": len(harfler_detay),
        "ebced_kebir": toplam_kebir,
        "ebced_menkut": toplam_menkut,
        "ebced_muhmel": toplam_muhmel,
        "rakam_degeri": rakam_toplami if rakam_toplami > 0 else None,
        "harfler": harfler_detay,
        "tarih_tahmini_miladi": hijri_to_miladi_approx(toplam_kebir) if (650 <= toplam_kebir <= 1450) else None,
        "tamiye_adaylari": tamiye_adaylari,
        "hedef_analiz": hedef_analiz,
    }


def yazdir_rapor(sonuc, detay=False):
    print("=" * 70)
    print("📜  EBCED HESABI VE TA'MİYE (TARİH DÜŞÜRME) ANALİZİ (v2)")
    print(f"Metin: {sonuc['orijinal_metin']}")
    print("-" * 70)
    print(f"🔢  EBCED-İ KEBÎR (Tâm / Asıl Değer)       : {sonuc['ebced_kebir']}")
    print(f"🟢  EBCED-İ MENKÛT (Cevherî / Noktalı)     : {sonuc['ebced_menkut']}")
    print(f"⚪  EBCED-İ MÜHMEL (Sâde / Noktasız)       : {sonuc['ebced_muhmel']}")

    if sonuc["rakam_degeri"]:
        print(f"📅  İçerikteki Ebced Dışı Rakam Değeri     : {sonuc['rakam_degeri']}")

    if sonuc.get("tamiye_adaylari"):
        print("\n💡  TARİH DÜŞÜRME & TA'MİYE (TÂM / MÜCEVHER / MÜHMEL / İHRÂC) ADAYLARI:")
        for a in sonuc["tamiye_adaylari"]:
            print(f"    • {a['uslub']:<52}: Hicrî {a['hicri']} ≈ Milâdî {a['miladi']} ({a['formul']})")

    if sonuc.get("hedef_analiz"):
        ha = sonuc["hedef_analiz"]
        print(f"\n🎯  HEDEF YIL ANALİZİ (Hicrî {ha['hedef_hicri']} / Milâdî {ha['hedef_miladi']}):")
        print(f"    -> {ha['yorum']} (Farklar: Tâm={ha['fark_kebir']:+d}, Cevherî={ha['fark_menkut']:+d}, Mühmel={ha['fark_muhmel']:+d})")

    if detay and sonuc["harfler"]:
        print("\n" + "-" * 70)
        print("🔍  HARF HARF HESAP DÖKÜMÜ:")
        print(f"{'Sıra':<5} {'Harf':<6} {'Adı':<22} {'Nokta Durumu':<16} {'Değer':<8}")
        print("-" * 70)
        for idx, h in enumerate(sonuc["harfler"], start=1):
            durum = "Noktalı" if h["noktali"] else "Noktasız"
            print(f"{idx:<5} {h['harf']:<6} {h['ad']:<22} {durum:<16} {h['deger']:<8}")
        print("-" * 70)
        print(f"Toplam {sonuc['harf_sayisi']} harf işlendi.")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="Osmanlı Ebced Hesabı (Kebîr, Menkût, Mühmel) ve Ta'miye Tarih Düşürme")
    parser.add_argument("metin", help="Hesaplanacak Arap harfli veya Osmanlıca mısra/kelime (örn: 'عاشق اولدم')")
    parser.add_argument("--detay", "-d", action="store_true", help="Harf harf döküm tablosunu göster")
    parser.add_argument("--te-merbuta", type=int, default=400, choices=[400, 5], help="Te-i merbûta (ة) değeri: 400 veya 5")
    parser.add_argument("--hedef-yil", type=int, default=None, help="Karşılaştırılacak hedef Hicrî yıl (Ta'miye fark hesabı için)")
    parser.add_argument("--json", action="store_true", help="JSON formatında çıktı ver")

    args = parser.parse_args()
    sonuc = hesapla_ebced(args.metin, te_merbuta_val=args.te_merbuta, hedef_yil=args.hedef_yil)

    if args.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))
    else:
        yazdir_rapor(sonuc, detay=args.detay)


if __name__ == "__main__":
    main()
