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


_EXTRA_BOA_FONLAR: Dict[str, Dict[str, str]] = {
    "A.AMD": {
        "ad": "Sadâret Âmedî Kalemi Evrâkı",
        "kurum": "Bâb-ı Âlî / Sadâret",
        "donem": "1789-1922",
        "aciklama": "Padişaha arz edilen resmî tezkire ve mazbataların kalem evrâkı"
    },
    "A.DVN": {
        "ad": "Dîvân-ı Hümâyûn Kalemi",
        "kurum": "Dîvân-ı Hümâyûn",
        "donem": "1600–1860",
        "aciklama": "Divân-ı Hümâyûn belgeleri ve arzuhalleri."
    },
    "A.DVN.DVE": {
        "ad": "Düvel-i Ecnebiyye Kalemi",
        "kurum": "Dîvân-ı Hümâyûn",
        "donem": "1839–1860",
        "aciklama": "Yabancı devletler ve elçiliklerle ilgili evrak."
    },
    "A.DVN.KLB": {
        "ad": "Kalemiyye ve Kırtasiye",
        "kurum": "Dîvân-ı Hümâyûn",
        "donem": "1839–1860",
        "aciklama": "Kalem işleri ve tevcihat evrakı."
    },
    "A.DVN.MHM": {
        "ad": "Dîvân-ı Hümâyûn Mühimme Kalemi",
        "kurum": "Dîvân-ı Hümâyûn",
        "donem": "1553-1905",
        "aciklama": "Mühimme defteri hüküm müsveddeleri ve ekleri"
    },
    "A.DVN.NMH": {
        "ad": "Dîvân-ı Hümâyûn Nâme-i Hümâyûn Kalemi",
        "kurum": "Dîvân-ı Hümâyûn",
        "donem": "1600-1918",
        "aciklama": "Yabancı hükümdarlara gönderilen nâme-i hümâyûnlar"
    },
    "A.DVN.ŞKT": {
        "ad": "Dîvân-ı Hümâyûn Şikâyet Kalemi",
        "kurum": "Dîvân-ı Hümâyûn",
        "donem": "1649-1837",
        "aciklama": "Tebaanın şikâyet arzuhalleri üzerine yazılan ahkâm hükümleri"
    },
    "A.MKT": {
        "ad": "Sadâret Mektûbî Kalemi Evrâkı",
        "kurum": "Bâb-ı Âlî / Sadâret",
        "donem": "1836-1849",
        "aciklama": "Sadâret mektûbî kalemi genel yazışmaları"
    },
    "A.MKT.DV": {
        "ad": "Sadâret Mektûbî Kalemi Deâvî",
        "kurum": "Bâb-ı Âlî / Adliye",
        "donem": "1849-1862",
        "aciklama": "Hukuk ve ceza davalarına dair sadâret evrâkı"
    },
    "A.MKT.MVL": {
        "ad": "Sadâret Mektûbî Meclis-i Vâlâ",
        "kurum": "Sadâret",
        "donem": "1849–1862",
        "aciklama": "Meclis-i Vâlâ mazbataları üzerine yapılan sadâret yazışmaları."
    },
    "A.MKT.ŞD": {
        "ad": "Sadâret Mektûbî Kalemi Şûrâ-yı Devlet",
        "kurum": "Şûrâ-yı Devlet",
        "donem": "1868-1922",
        "aciklama": "Şûrâ-yı Devlet ile Sadâret arası yazışmalar"
    },
    "A.MTZ.01": {
        "ad": "Mümtâz Eyâletler — Mısır",
        "kurum": "Sadâret",
        "donem": "1839–1922",
        "aciklama": "Mısır eyâleti yazışmaları."
    },
    "A.MTZ.04": {
        "ad": "Mümtâz Eyâletler — Bulgaristan",
        "kurum": "Sadâret",
        "donem": "1878–1908",
        "aciklama": "Bulgaristan prensliği yazışmaları."
    },
    "A.MTZ.05": {
        "ad": "Mümtâz Eyâletler — Cebel-i Lübnân",
        "kurum": "Sadâret",
        "donem": "1861–1918",
        "aciklama": "Cebel-i Lübnân mutasarrıflığı."
    },
    "A.MTZ.GR": {
        "ad": "Mümtâz Eyâletler — Girid",
        "kurum": "Sadâret",
        "donem": "1868–1913",
        "aciklama": "Girit eyâleti/vilâyeti."
    },
    "A.MTZ.KB": {
        "ad": "Mümtâz Eyâletler — Kıbrıs",
        "kurum": "Sadâret",
        "donem": "1878–1914",
        "aciklama": "Kıbrıs ile ilgili yazışmalar."
    },
    "A.NŞT": {
        "ad": "Dîvân-ı Hümâyûn Nişân Kalemi",
        "kurum": "Dîvân-ı Hümâyûn",
        "donem": "1500–1922",
        "aciklama": "Berat, ferman, nişan ve temliknâme kayıtları."
    },
    "AE": {
        "ad": "Ali Emîrî Tasnifi",
        "kurum": "Padişah Dönemleri",
        "donem": "1299-1839",
        "aciklama": "Padişahlara göre kronolojik ayrılmış ferman, berat ve evrâk"
    },
    "AE.OSMN": {
        "ad": "Ali Emîrî — Osman Gazi",
        "kurum": "Tarihî Tasnif",
        "donem": "1299–1326",
        "aciklama": "I. Osman dönemi belgeleri."
    },
    "AE.SABH": {
        "ad": "Ali Emîrî — I. Abdülhamîd",
        "kurum": "Tarihî Tasnif",
        "donem": "1774–1789",
        "aciklama": "I. Abdülhamîd dönemi belgeleri."
    },
    "AE.SAHM": {
        "ad": "Ali Emîrî — I./III. Ahmed",
        "kurum": "Tarihî Tasnif",
        "donem": "1603–1730",
        "aciklama": "Ahmedler dönemi belgeleri."
    },
    "AE.SBYZ": {
        "ad": "Ali Emîrî — II. Bâyezîd",
        "kurum": "Tarihî Tasnif",
        "donem": "1481–1512",
        "aciklama": "II. Bâyezîd dönemi belgeleri."
    },
    "AE.SMHD": {
        "ad": "Ali Emîrî — I. Mahmûd",
        "kurum": "Tarihî Tasnif",
        "donem": "1730–1754",
        "aciklama": "I. Mahmûd dönemi belgeleri."
    },
    "AE.SMMD": {
        "ad": "Ali Emîrî — II. Mehmed (Fâtih)",
        "kurum": "Tarihî Tasnif",
        "donem": "1451–1481",
        "aciklama": "Fâtih dönemi belgeleri."
    },
    "AE.SMRD": {
        "ad": "Ali Emîrî — III./IV. Murâd",
        "kurum": "Tarihî Tasnif",
        "donem": "1574–1640",
        "aciklama": "Murâdlar dönemi belgeleri."
    },
    "AE.SMST": {
        "ad": "Ali Emîrî — II./III. Mustafâ",
        "kurum": "Tarihî Tasnif",
        "donem": "1695–1774",
        "aciklama": "Mustafâlar dönemi belgeleri."
    },
    "AE.SSLM": {
        "ad": "Ali Emîrî — I. Selîm (Yavuz)",
        "kurum": "Tarihî Tasnif",
        "donem": "1512–1520",
        "aciklama": "I. Selîm dönemi belgeleri."
    },
    "AE.SSLY": {
        "ad": "Ali Emîrî — I. Süleyman (Kânûnî)",
        "kurum": "Tarihî Tasnif",
        "donem": "1520–1566",
        "aciklama": "Kânûnî dönemi belgeleri."
    },
    "AE.SİBR": {
        "ad": "Ali Emîrî — Sultan İbrâhîm",
        "kurum": "Tarihî Tasnif",
        "donem": "1640–1648",
        "aciklama": "Sultan İbrâhîm dönemi belgeleri."
    },
    "C.ADL": {
        "ad": "Cevdet — Adliye",
        "kurum": "Cevdet Tasnifi",
        "donem": "1500–1839",
        "aciklama": "Cevdet tasnifindeki kadılık, dava ve ilâm belgeleri."
    },
    "C.AS": {
        "ad": "Cevdet — Askeriye",
        "kurum": "Cevdet Tasnifi",
        "donem": "1500–1839",
        "aciklama": "Cevdet tasnifindeki askerî yazışmalar, tayinler ve sefer kayıtları."
    },
    "C.BH": {
        "ad": "Cevdet Bahriye",
        "kurum": "Tersâne-i Âmire / Kaptan Paşa",
        "donem": "1600-1839",
        "aciklama": "Donanma, gemi inşası, tersâne ve denizcilik evrâkı"
    },
    "C.BLD": {
        "ad": "Cevdet — Belediye",
        "kurum": "Cevdet Tasnifi",
        "donem": "1500–1839",
        "aciklama": "Narh, esnaf, imar, su yolları ve şehir hizmetleri belgeleri."
    },
    "C.DRB": {
        "ad": "Cevdet Darbhâne",
        "kurum": "Darbhâne-i Âmire",
        "donem": "1600-1839",
        "aciklama": "Sikke darbı, maden, ayar ve darbhâne muhasebesi"
    },
    "C.HR": {
        "ad": "Cevdet Hâriciye",
        "kurum": "Reîsülküttâblık / Hâriciye",
        "donem": "1600-1839",
        "aciklama": "Elçilikler, konsolosluklar, antlaşmalar ve sınır işleri"
    },
    "C.MF": {
        "ad": "Cevdet — Maârif",
        "kurum": "Cevdet Tasnifi",
        "donem": "1500–1839",
        "aciklama": "Medrese, müderrislik, kütüphane ve eğitim belgeleri."
    },
    "C.MTZ": {
        "ad": "Cevdet — Eyâlât-ı Mümtâze",
        "kurum": "Cevdet Tasnifi",
        "donem": "1600–1860",
        "aciklama": "İmtiyazlı eyâletler."
    },
    "C.NF": {
        "ad": "Cevdet Nâfia",
        "kurum": "Mimarlık / Nâfia",
        "donem": "1600-1839",
        "aciklama": "Yol, köprü, su yolu, kanal ve bayındırlık işleri"
    },
    "C.SH": {
        "ad": "Cevdet Sıhhiye",
        "kurum": "Hekimbaşı / Sıhhiye",
        "donem": "1600-1839",
        "aciklama": "Hastane, karantina, tabip, eczane ve salgın belgeleri"
    },
    "C.SM": {
        "ad": "Cevdet Saray",
        "kurum": "Saray-ı Hümâyûn / Matbah-ı Âmire",
        "donem": "1600-1839",
        "aciklama": "Saray masrafları, harem, has ahır ve hediyeler"
    },
    "C.TZ": {
        "ad": "Cevdet Timar",
        "kurum": "Defterhâne / Timar",
        "donem": "1600-1839",
        "aciklama": "Timar, zeâmet tevcihi ve dirlik ihtilafları"
    },
    "C.ZB": {
        "ad": "Cevdet Zabtiye",
        "kurum": "Yeniçeri Ağası / Zabtiye",
        "donem": "1600-1839",
        "aciklama": "Asayiş, eşkıyalık, sürgün, kalebendlik ve zabıta"
    },
    "C.İKTS": {
        "ad": "Cevdet İktisat",
        "kurum": "Hazine / Ticaret",
        "donem": "1600-1839",
        "aciklama": "Esnaf, ticaret, gümrük, imalâthâne ve sanayi belgeleri"
    },
    "D.BŞM": {
        "ad": "Bâb-ı Defterî Başmuhâsebe Kalemi",
        "kurum": "Defterdarlık",
        "donem": "1550-1838",
        "aciklama": "Devletin ana gelir-gider ve muhasebe evrâkı"
    },
    "D.CMH": {
        "ad": "Bâb-ı Defterî Cizye Muhâsebesi",
        "kurum": "Defterdarlık",
        "donem": "1600-1838",
        "aciklama": "Gayrimüslim cizye tahsilat ve evrâk kayıtları"
    },
    "D.CRD": {
        "ad": "Bâb-ı Defterî Cerîde",
        "kurum": "Bâb-ı Defterî",
        "donem": "1650–1840",
        "aciklama": "Cerîde ve yoklama defterleri."
    },
    "D.HMH": {
        "ad": "Bâb-ı Defterî Haremeyn Muhâsebesi",
        "kurum": "Bâb-ı Defterî",
        "donem": "1600–1840",
        "aciklama": "Haremeyn vakıfları muhasebesi."
    },
    "D.MKF": {
        "ad": "Bâb-ı Defterî Mevkûfât",
        "kurum": "Bâb-ı Defterî",
        "donem": "1600–1840",
        "aciklama": "Avârız ve nüzül kayıtları."
    },
    "D.MMK": {
        "ad": "Bâb-ı Defterî Maliye'den Müdevver",
        "kurum": "Bâb-ı Defterî",
        "donem": "1550–1840",
        "aciklama": "Bâb-ı Defterî maliye kayıtları."
    },
    "D.TŞF": {
        "ad": "Bâb-ı Defterî Teşrîfât",
        "kurum": "Bâb-ı Defterî",
        "donem": "1650–1840",
        "aciklama": "Protokol ve teşrîfat."
    },
    "D.YNÇ": {
        "ad": "Bâb-ı Defterî Yeniçeri Kalemi",
        "kurum": "Bâb-ı Defterî",
        "donem": "1550–1826",
        "aciklama": "Yeniçeri mevâcib ve esâmî kayıtları."
    },
    "DH.EUM": {
        "ad": "Dâhiliye Emniyet-i Umûmiye Müdüriyeti",
        "kurum": "Emniyet-i Umûmiye",
        "donem": "1909–1922",
        "aciklama": "Asayiş, pasaport, dernekler ve polis teşkilatı yazışmaları."
    },
    "DH.EUM.AYŞ": {
        "ad": "Emniyet-i Umûmiyye Asayiş",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1909–1922",
        "aciklama": "Genel asayiş şubesi."
    },
    "DH.EUM.ECB": {
        "ad": "Emniyet-i Umûmiyye Ecânib",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1909–1922",
        "aciklama": "Yabancı uyruklular şubesi."
    },
    "DH.EUM.KLU": {
        "ad": "Emniyet-i Umûmiyye Kalem-i Umûmî",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1909–1922",
        "aciklama": "Genel yazı işleri."
    },
    "DH.EUM.MTK": {
        "ad": "Emniyet-i Umûmiyye Müteferrik",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1909–1922",
        "aciklama": "Müteferrik emniyet işleri."
    },
    "DH.EUM.THR": {
        "ad": "Emniyet-i Umûmiyye Tahrîrât",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1909–1922",
        "aciklama": "Tahrirat şubesi."
    },
    "DH.EUM.VRK": {
        "ad": "Emniyet-i Umûmiyye Evrâk",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1909–1922",
        "aciklama": "Evrak şubesi."
    },
    "DH.HMŞ": {
        "ad": "Dâhiliye Hukuk Müşâvirliği",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1911–1922",
        "aciklama": "Hukuki mütalaalar."
    },
    "DH.KMS": {
        "ad": "Dâhiliye Kalem-i Mahsûs",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1913–1922",
        "aciklama": "İçişleri Bakanlığı özel kalem evrakı."
    },
    "DH.MB.HPS": {
        "ad": "Dâhiliye Mebânî-i Emîriyye ve Hapishâneler",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1912–1922",
        "aciklama": "Kamu binaları ve hapishane kayıtları."
    },
    "DH.MUİ": {
        "ad": "Dâhiliye Muhâberât-ı Umûmiye İdâresi",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1909-1910",
        "aciklama": "II. Meşrutiyet başı taşra genel yazışmaları"
    },
    "DH.SAİD": {
        "ad": "Dâhiliye Sicill-i Ahvâl İdâresi Defterleri",
        "kurum": "Sicill-i Ahvâl Komisyonu",
        "donem": "1879-1909",
        "aciklama": "Osmanlı memurlarının biyografi ve görev kayıtları (~200 defter)"
    },
    "DH.SN.THR": {
        "ad": "Dâhiliye Sicill-i Nüfûs Tahrîrât",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1880–1922",
        "aciklama": "Nüfus kayıt yazışmaları."
    },
    "DH.SYS": {
        "ad": "Dâhiliye Siyâsî",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1910–1914",
        "aciklama": "Siyasi işler."
    },
    "DH.UMVM": {
        "ad": "Dâhiliye Umûr-ı Mahalliye-i Vilâyât",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1914–1922",
        "aciklama": "Vilâyet mahalli işleri."
    },
    "DH.İ.UM": {
        "ad": "Dâhiliye İdâre-i Umûmiye",
        "kurum": "Dâhiliye Nezâreti",
        "donem": "1914-1922",
        "aciklama": "I. Dünya Savaşı ve Mütareke dönemi genel idare evrâkı"
    },
    "EV.HMH": {
        "ad": "Evkâf Haremeyn Muhâsebesi",
        "kurum": "Evkâf Nezâreti",
        "donem": "1826–1922",
        "aciklama": "Haremeyn vakıfları."
    },
    "EV.HMH.d": {
        "ad": "Evkâf Haremeyn Muhasebesi Defterleri",
        "kurum": "Evkâf Nezâreti",
        "donem": "1600–1900",
        "aciklama": "Mekke ve Medine vakıflarının gelir-gider defterleri."
    },
    "EV.MKT": {
        "ad": "Evkâf Mektûbî Kalemi",
        "kurum": "Evkâf Nezâreti",
        "donem": "1836–1922",
        "aciklama": "Evkâf yazışmaları."
    },
    "EV.THR": {
        "ad": "Evkâf Tahrîrât",
        "kurum": "Evkâf Nezâreti",
        "donem": "1840–1922",
        "aciklama": "Vakıf tahrirat evrakı."
    },
    "EV.d": {
        "ad": "Evkâf Defterleri",
        "kurum": "Evkâf Nezâreti",
        "donem": "1826–1922",
        "aciklama": "Vakıf muhasebe ve esas defterleri."
    },
    "HR.H": {
        "ad": "Hâriciye Hukuk",
        "kurum": "Hâriciye Nezâreti",
        "donem": "1840–1922",
        "aciklama": "Milletlerarası hukuk ve anlaşmazlıklar."
    },
    "HR.MKT": {
        "ad": "Hâriciye Mektûbî Kalemi",
        "kurum": "Hâriciye Nezâreti",
        "donem": "1840-1895",
        "aciklama": "Dışişleri Türkçe yazışmaları"
    },
    "HR.SFR": {
        "ad": "Hâriciye Sefâretler",
        "kurum": "Hâriciye Nezâreti",
        "donem": "1840–1922",
        "aciklama": "Elçilik yazışmaları."
    },
    "HR.TH": {
        "ad": "Hâriciye Tahrîrât",
        "kurum": "Hâriciye Nezâreti",
        "donem": "1850–1922",
        "aciklama": "Tahrirat kalemi."
    },
    "HR.TO": {
        "ad": "Hâriciye Tercüme Odası",
        "kurum": "Hâriciye Nezâreti",
        "donem": "1839–1922",
        "aciklama": "Yabancı dildeki belgelerin Osmanlıca tercümeleri."
    },
    "HR.İD": {
        "ad": "Hâriciye İdâre",
        "kurum": "Hâriciye Nezâreti",
        "donem": "1840–1922",
        "aciklama": "İdari dış işleri."
    },
    "KK.d": {
        "ad": "Kâmil Kepeci Tasnifi Defterleri",
        "kurum": "Dîvân / Bâb-ı Defterî",
        "donem": "1450-1850",
        "aciklama": "Ruûs, ahkâm, mukâtaa, mevkûfât ve muhtelif defterler"
    },
    "MF.ALY": {
        "ad": "Maârif Mekâtib-i Âliye",
        "kurum": "Maârif Nezâreti",
        "donem": "1870–1922",
        "aciklama": "Yüksekokullar ve Dârülfünûn."
    },
    "MF.İBT": {
        "ad": "Maârif Mekâtib-i İbtidâiyye",
        "kurum": "Maârif Nezâreti",
        "donem": "1870–1922",
        "aciklama": "İlkokullar."
    },
    "ML.CRF": {
        "ad": "Maliye Sarfiyât",
        "kurum": "Maliye Nezâreti",
        "donem": "1840–1922",
        "aciklama": "Harcama kayıtları."
    },
    "ML.EEM": {
        "ad": "Maliye Emlâk-i Emîriyye",
        "kurum": "Maliye Nezâreti",
        "donem": "1840–1922",
        "aciklama": "Devlet taşınmazları."
    },
    "ML.MSF": {
        "ad": "Maliye Masârıfât",
        "kurum": "Maliye Nezâreti",
        "donem": "1840–1922",
        "aciklama": "Masraf defter ve belgeleri."
    },
    "ML.VRD.TMT.d": {
        "ad": "Temettüât Defterleri",
        "kurum": "Mâliye Nezâreti",
        "donem": "1844–1845",
        "aciklama": "Hâne bazında arazi, hayvan, meslek ve yıllık gelir tespiti defterleri."
    },
    "ML.ŞFR": {
        "ad": "Maliye Şifre",
        "kurum": "Maliye Nezâreti",
        "donem": "1885–1922",
        "aciklama": "Mali şifreli yazışmalar."
    },
    "MV": {
        "ad": "Meclis-i Vükelâ Mazbataları",
        "kurum": "Bâb-ı Âlî",
        "donem": "1885-1922",
        "aciklama": "Osmanlı Bakanlar Kurulu (Meclis-i Vükelâ) karar mazbataları"
    },
    "MVL": {
        "ad": "Meclis-i Vâlâ Evrâkı",
        "kurum": "Meclis-i Vâlâ",
        "donem": "1840–1868",
        "aciklama": "Tanzimat yüksek meclis karar ve mazbataları."
    },
    "NFS.d": {
        "ad": "Nüfus Defterleri",
        "kurum": "Cerîde Odası / Nüfus Nezâreti",
        "donem": "1830–1900+",
        "aciklama": "Müslim ve gayrimüslim erkek nüfusun yaş, eşkâl ve meslek kayıtları."
    },
    "T.HFN": {
        "ad": "Tapu / Defterhâne",
        "kurum": "Defterhâne-i Hâkânî",
        "donem": "1500–1922",
        "aciklama": "Tapu ve mülkiyet kayıtları."
    },
    "TS.MA.d": {
        "ad": "Topkapı Sarayı Müzesi Arşivi Defterleri",
        "kurum": "Saray Arşivi",
        "donem": "1450–1922",
        "aciklama": "Saray defter serisi."
    },
    "TS.MA.e": {
        "ad": "Topkapı Sarayı Müzesi Arşivi Evrakı",
        "kurum": "Saray Arşivi",
        "donem": "1450–1922",
        "aciklama": "Saray evrak serisi."
    },
    "Y.A.HUS": {
        "ad": "Yıldız Sadâret Husûsî Marûzât",
        "kurum": "Yıldız / Sadâret",
        "donem": "1876–1909",
        "aciklama": "Sadrazamlığın saraya sunduğu özel maruzatlar."
    },
    "Y.A.RES": {
        "ad": "Yıldız Sadâret Resmî Marûzât",
        "kurum": "Yıldız / Sadâret",
        "donem": "1876–1909",
        "aciklama": "Meclis-i Vükelâ mazbataları ve resmî sadâret maruzatları."
    },
    "Y.PRK.ASK": {
        "ad": "Yıldız Perakende Askerî Marûzât",
        "kurum": "Yıldız Sarayı",
        "donem": "1877-1909",
        "aciklama": "Seraskerlik ve ordu kumandanlıkları marûzâtı"
    },
    "Y.PRK.AZJ": {
        "ad": "Yıldız Perâkende — Arzuhal ve Jurnaller",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Arzuhal ve jurnal kayıtları."
    },
    "Y.PRK.BŞK": {
        "ad": "Yıldız Perâkende — Başkitâbet",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Başkitâbet dairesi."
    },
    "Y.PRK.DH": {
        "ad": "Yıldız Perâkende — Dâhiliye",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "İç işleri perakende."
    },
    "Y.PRK.EŞA": {
        "ad": "Yıldız Perâkende — Elçilik/Şehbenderlik",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Dış temsilcilik yazışmaları."
    },
    "Y.PRK.HH": {
        "ad": "Yıldız Perâkende — Hazine-i Hassa",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Hazine-i Hassa işleri."
    },
    "Y.PRK.HR": {
        "ad": "Yıldız Perâkende — Hâriciye",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Dışişleri perakende."
    },
    "Y.PRK.KOM": {
        "ad": "Yıldız Perâkende — Komisyonlar",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Özel komisyon evrakı."
    },
    "Y.PRK.MF": {
        "ad": "Yıldız Perâkende — Maârif",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Eğitim işleri."
    },
    "Y.PRK.ML": {
        "ad": "Yıldız Perâkende — Maliye",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Maliye perakende."
    },
    "Y.PRK.MYD": {
        "ad": "Yıldız Perâkende — Yâverân ve Maiyyet",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Yaverler ve saray maiyeti."
    },
    "Y.PRK.PT": {
        "ad": "Yıldız Perâkende — Posta ve Telgraf",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Haberleşme."
    },
    "Y.PRK.SH": {
        "ad": "Yıldız Perâkende — Sıhhiye",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Sağlık işleri."
    },
    "Y.PRK.TKM": {
        "ad": "Yıldız Perâkende — Tahrirât-ı Ecnebiyye",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Yabancı dil evrakı."
    },
    "Y.PRK.UM": {
        "ad": "Yıldız Perakende Umum Vilâyetler Tahrîrâtı",
        "kurum": "Yıldız Sarayı",
        "donem": "1877-1909",
        "aciklama": "Valilerden doğrudan Yıldız Sarayı'na yazılan tahrîrât"
    },
    "Y.PRK.ZB": {
        "ad": "Yıldız Perâkende — Zabtiye",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "Asayiş ve zabtiye."
    },
    "Y.PRK.ŞFR": {
        "ad": "Yıldız Perakende Şifre Telgraflar",
        "kurum": "Yıldız Sarayı",
        "donem": "1877-1909",
        "aciklama": "Saraya gelen şifreli telgraflar"
    },
    "Y.PRK.ŞH": {
        "ad": "Yıldız Perâkende — Şehremâneti",
        "kurum": "Yıldız Sarayı",
        "donem": "1876–1909",
        "aciklama": "İstanbul belediyesi."
    },
    "ZB": {
        "ad": "Zabtiye Nezâreti Evrâkı",
        "kurum": "Zabtiye Nezâreti",
        "donem": "1879-1909",
        "aciklama": "İstanbul ve taşra polis, pasaport, mürûr tezkiresi ve asayiş"
    },
    "İ.AS": {
        "ad": "İrâde — Askeriye",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1892–1916",
        "aciklama": "Askerî konulara dair irâdeler."
    },
    "İ.AZN": {
        "ad": "İrâde — Adliye ve Mezâhib",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1892–1916",
        "aciklama": "Adalet ve mezhepler irâdeleri."
    },
    "İ.BH": {
        "ad": "İrâde — Bahriye",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1892–1916",
        "aciklama": "Donanma ve bahriye irâdeleri."
    },
    "İ.DUİT": {
        "ad": "İrâde Dosya Usûlü İrâdeler Tasnifi",
        "kurum": "Mâbeyn-i Hümâyûn",
        "donem": "1916-1922",
        "aciklama": "Son dönem dosya usulü padişah irâdeleri"
    },
    "İ.EV": {
        "ad": "İrâde — Evkâf",
        "kurum": "Mâbeyn / Evkâf",
        "donem": "1839–1922",
        "aciklama": "Vakıf tamirleri ve tevliyet işlerine dair irâdeler."
    },
    "İ.HR": {
        "ad": "İrâde — Hâriciye",
        "kurum": "Mâbeyn / Hâriciye",
        "donem": "1839–1892",
        "aciklama": "Dış politika ve antlaşma konularında Padişah irâdeleri."
    },
    "İ.MF": {
        "ad": "İrâde — Maârif",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1892–1916",
        "aciklama": "Eğitim irâdeleri."
    },
    "İ.ML": {
        "ad": "İrâde — Mâliye",
        "kurum": "Mâbeyn / Mâliye",
        "donem": "1839–1892",
        "aciklama": "Vergi, bütçe ve maliye konularında Padişah irâdeleri."
    },
    "İ.MMS": {
        "ad": "İrâde — Meclis-i Mahsûs",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1854–1892",
        "aciklama": "Meclis-i Mahsûs mazbataları üzerine irâdeler."
    },
    "İ.MVL": {
        "ad": "İrâde — Meclis-i Vâlâ",
        "kurum": "Meclis-i Vâlâ-yı Ahkâm-ı Adliye",
        "donem": "1839–1868",
        "aciklama": "Tanzimat döneminin en yüksek yargı/idare meclisi kararlarına dayalı irâdeler."
    },
    "İ.NF": {
        "ad": "İrâde — Nâfia",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1892–1916",
        "aciklama": "Bayındırlık irâdeleri."
    },
    "İ.OM": {
        "ad": "İrâde — Orman ve Me‘âdin",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1892–1916",
        "aciklama": "Orman, maden ve ziraat."
    },
    "İ.PT": {
        "ad": "İrâde — Posta ve Telgraf",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1892–1916",
        "aciklama": "Haberleşme irâdeleri."
    },
    "İ.RSM": {
        "ad": "İrâde — Rüsûmât",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1892–1916",
        "aciklama": "Gümrük ve vergi irâdeleri."
    },
    "İ.TAL": {
        "ad": "İrâde — Taltîfât",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1892–1916",
        "aciklama": "Nişan ve madalya irâdeleri."
    },
    "İ.TNF": {
        "ad": "İrâde — Ticâret ve Nâfia",
        "kurum": "Mâbeyn / Sadâret",
        "donem": "1892–1916",
        "aciklama": "Ticaret ve imar irâdeleri."
    },
    "İE": {
        "ad": "İbnülemin Tasnifi",
        "kurum": "Konu Bazlı",
        "donem": "1400-1839",
        "aciklama": "Adliye, askeriye, dahiliye, evkaf, hatt-ı hümâyûn, maliye, tevcihat"
    },
    "ŞSC": {
        "ad": "Şer'iyye Sicilleri (Kadı Sicilleri)",
        "kurum": "Kadı Mahkemeleri",
        "donem": "1455–1924",
        "aciklama": "Hüccet, ilâm, tereke, vakfiye, nikâh ve narh kayıtlarının tutulduğu mahkeme defterleri."
    }
}
for _k, _v in _EXTRA_BOA_FONLAR.items():
    BOA_FONLAR.setdefault(_k, _v)

_LM_V1_BOA_FONLAR: Dict[str, Dict[str, str]] = {
    "TD": {"ad": "Tapu Tahrir Defterleri", "kurum": "Defterhâne-i Âmire", "donem": "15.-17. yy", "aciklama": "Osmanlı yerleşme, nüfus ve vergi tahrir defterleri (TT.d / TD atıfları)."},
    "A.DVNS.MHM.d": {"ad": "Bâb-ı Âsafî Dîvân-ı Hümâyûn Sicilleri Mühimme Defterleri", "kurum": "Dîvân-ı Hümâyûn", "donem": "16.-20. yy", "aciklama": "Padişah ve Dîvân-ı Hümâyûn hükümlerinin kaydedildiği temel mühimme defterleri."},
    "A.RSK": {"ad": "Bâb-ı Âsafî Ruûs Kalemi", "kurum": "Dîvân-ı Hümâyûn / Ruûs Kalemi", "donem": "16.-19. yy", "aciklama": "Tevcihat, atama, berat ve maaş ruûs kayıtları."},
    "MHM.d": {"ad": "Mühimme Defterleri (Kısa Atıf)", "kurum": "Dîvân-ı Hümâyûn", "donem": "16.-20. yy", "aciklama": "Mühimme defterlerine yapılan kısa arşiv atfı (A.DVNS.MHM.d eşdeğeri)."},
    "BŞK": {"ad": "Bâb-ı Âlî / Başkitâbet Tasnifi (Kısa Atıf)", "kurum": "Bâb-ı Âlî / Sadâret", "donem": "19.-20. yy", "aciklama": "Arşiv belgelerinde Başkitâbet veya ilgili kaleme yapılan kısa atıf."},
    "A.DVNS.NMH.d": {"ad": "Dîvân-ı Hümâyûn Nâme-i Hümâyûn Defterleri", "kurum": "Dîvân-ı Hümâyûn", "donem": "17.-20. yy", "aciklama": "Yabancı hükümdar ve hanlara gönderilen nâme-i hümâyûnların suret defterleri."},
    "MD": {"ad": "Mühimme Defteri (Yayın/Tahlil Kısa Atfı)", "kurum": "Dîvân-ı Hümâyûn", "donem": "16.-19. yy", "aciklama": "Devlet Arşivleri yayınlarında kullanılan standart Mühimme Defteri kısaltması."},
    "MM": {"ad": "Mâliyeden Müdevver Defterler (Kısa Atıf)", "kurum": "Mâliye Nezâreti", "donem": "15.-19. yy", "aciklama": "MAD.d fonu için kullanılan yaygın kısaltma."},
    "A.DVNS.KLB.d": {"ad": "Dîvân-ı Hümâyûn Kalebend Defterleri", "kurum": "Dîvân-ı Hümâyûn", "donem": "18.-19. yy", "aciklama": "Sürgün ve kalebendlik hükümlerinin kaydedildiği defterler."},
    "HR.HMŞ.İŞO": {"ad": "Hâriciye Nezâreti Hukuk Müşâvirliği İstişâre Odası", "kurum": "Hâriciye Nezâreti", "donem": "19.-20. yy", "aciklama": "Uluslararası hukuk, antlaşmalar ve konsolosluk ihtilafları mütalaaları."},
    "HR.SFR.3": {"ad": "Hâriciye Nezâreti Londra Sefâreti Belgeleri", "kurum": "Hâriciye Nezâreti", "donem": "19.-20. yy", "aciklama": "Londra Büyükelçiliği yazışma ve raporları."},
    "A.DVNS.AHK": {"ad": "Dîvân-ı Hümâyûn Ahkâm Defterleri", "kurum": "Dîvân-ı Hümâyûn", "donem": "18.-19. yy", "aciklama": "Vilâyet bazlı şikâyet ve ahkâm kayıtları."},
    "A.DVNS.DVE.d": {"ad": "Dîvân-ı Hümâyûn Düvel-i Ecnebiyye Defterleri", "kurum": "Dîvân-ı Hümâyûn", "donem": "16.-20. yy", "aciklama": "Yabancı devletlerle ahidnâme, ticaret ve diplomatik ilişki defterleri."},
    "DH.EUM.MH": {"ad": "Dâhiliye Nezâreti Emniyet-i Umûmiyye Müdîriyeti Muhâsebe Kalemi", "kurum": "Dâhiliye Nezâreti", "donem": "1909-1922", "aciklama": "Emniyet-i Umûmiyye mali ve muhasebe evrakı."},
    "A.DFE": {"ad": "Bâb-ı Âsafî Defterhâne-i Âmire", "kurum": "Defterhâne-i Âmire", "donem": "16.-19. yy", "aciklama": "Tımar, zeâmet ve has kayıtlarıyla ilgili defterhâne evrakı."},
    "A.MTZ": {"ad": "Bâb-ı Âsafî Eyalât-ı Mümtâze Kalemi", "kurum": "Sadâret / Eyalât-ı Mümtâze", "donem": "19.-20. yy", "aciklama": "İmtiyazlı eyaletlere (Mısır, Bulgaristan, Kıbrıs vb.) dair evrak."},
    "D.YNÇ.d": {"ad": "Bâb-ı Defterî Yeniçeri Kalemi Defterleri", "kurum": "Bâb-ı Defterî", "donem": "16.-19. yy", "aciklama": "Yeniçeri ulûfe, esâme ve yoklama defterleri."},
    "AE.SSLM.III": {"ad": "Ali Emîrî Tasnifi — Sultan III. Selim", "kurum": "Dîvân-ı Hümâyûn / Bâb-ı Âlî", "donem": "1789-1807", "aciklama": "III. Selim dönemine ait Ali Emîrî belgeleri."},
    "HH.d": {"ad": "Hatt-ı Hümâyûn Defterleri", "kurum": "Mâbeyn / Sadâret", "donem": "18.-19. yy", "aciklama": "Hatt-ı hümâyûn kayıt defterleri."},
    "DH.EUM.KADL": {"ad": "Dâhiliye Emniyet-i Umûmiyye Kalem-i Adlî", "kurum": "Dâhiliye Nezâreti", "donem": "1909-1922", "aciklama": "Adlî zabıta ve tahkikat evrakı."},
    "AE.SMMD.IV": {"ad": "Ali Emîrî Tasnifi — Sultan IV. Mehmed", "kurum": "Dîvân-ı Hümâyûn / Bâb-ı Âlî", "donem": "1648-1687", "aciklama": "IV. Mehmed dönemine ait Ali Emîrî belgeleri."},
    "A.DVN.DVE.d": {"ad": "Dîvân-ı Hümâyûn Düvel-i Ecnebiyye Defterleri (A.DVN)", "kurum": "Dîvân-ı Hümâyûn", "donem": "16.-19. yy", "aciklama": "Düvel-i Ecnebiyye defter serisi."},
    "Y.PRK.A": {"ad": "Yıldız Perakende — Sadâret Maruzatı", "kurum": "Yıldız Sarayı / Mâbeyn", "donem": "1876-1909", "aciklama": "Sadâret'ten Yıldız Sarayı'na sunulan perakende maruzat."},
    "Y.PRK.EV": {"ad": "Yıldız Perakende — Evkâf Nezâreti Maruzatı", "kurum": "Yıldız Sarayı / Evkâf", "donem": "1876-1909", "aciklama": "Evkâf Nezâreti'nden Yıldız Sarayı'na sunulan maruzat."},
    "DH.EUM.EMN": {"ad": "Dâhiliye Emniyet-i Umûmiyye Emniyet Şubesi", "kurum": "Dâhiliye Nezâreti", "donem": "1909-1922", "aciklama": "İç güvenlik, asayiş ve istihbarat yazışmaları."},
    "DH.EUM.MEM": {"ad": "Dâhiliye Emniyet-i Umûmiyye Memûrîn Kalemi", "kurum": "Dâhiliye Nezâreti", "donem": "1909-1922", "aciklama": "Emniyet teşkilatı memur tayin ve sicil işleri."},
    "Y.PRK.M": {"ad": "Yıldız Perakende — Müfettişlikler ve Komisyonlar", "kurum": "Yıldız Sarayı / Mâbeyn", "donem": "1876-1909", "aciklama": "Yıldız dönemi müfettiş ve komisyon raporları."},
    "A.DVNS.ŞKT.d": {"ad": "Dîvân-ı Hümâyûn Şikâyet Defterleri", "kurum": "Dîvân-ı Hümâyûn", "donem": "17.-19. yy", "aciklama": "Tebaanın şikâyetleri ve verilen hükümlerin kaydedildiği defterler."},
    "DH.EUM.ADL": {"ad": "Dâhiliye Emniyet-i Umûmiyye Adlî İşler", "kurum": "Dâhiliye Nezâreti", "donem": "1909-1922", "aciklama": "Emniyet-i Umûmiyye adlî takip evrakı."},
    "DH.EUM.LVZ": {"ad": "Dâhiliye Emniyet-i Umûmiyye Levâzım Kalemi", "kurum": "Dâhiliye Nezâreti", "donem": "1909-1922", "aciklama": "Polis teşkilatı teçhizat ve levâzım yazışmaları."},
    "A.AMD.KRM": {"ad": "Bâb-ı Âsafî Âmedî Kalemi — Kırım", "kurum": "Sadâret / Âmedî Kalemi", "donem": "18.-19. yy", "aciklama": "Kırım ile ilgili Âmedî Kalemi yazışmaları."},
    "Y.PRK.MŞ": {"ad": "Yıldız Perakende — Meşihat Dairesi Maruzatı", "kurum": "Yıldız Sarayı / Meşihat", "donem": "1876-1909", "aciklama": "Şeyhülislâmlık'tan Yıldız Sarayı'na sunulan maruzat."},
    "D.BRZ.d": {"ad": "Bâb-ı Defterî Büyük Rûznâmçe Kalemi Defterleri", "kurum": "Bâb-ı Defterî", "donem": "16.-19. yy", "aciklama": "Hazine günlük gelir-gider rûznâmçe defterleri."},
    "D.TŞF.d": {"ad": "Bâb-ı Defterî Teşrîfât Kalemi Defterleri", "kurum": "Bâb-ı Defterî", "donem": "17.-19. yy", "aciklama": "Devlet teşrifat ve protokol defterleri."},
    "Y.PRK.TNF": {"ad": "Yıldız Perakende — Tenkîhat ve Islâhat", "kurum": "Yıldız Sarayı / Mâbeyn", "donem": "1876-1909", "aciklama": "Islahat ve teşkilat düzenleme raporları."},
    "Y.PRK.GZT": {"ad": "Yıldız Perakende — Gazeteler ve Matbûât", "kurum": "Yıldız Sarayı / Mâbeyn", "donem": "1876-1909", "aciklama": "Basın takibi ve gazete kupür/raporları."},
    "DH.İUM": {"ad": "Dâhiliye Nezâreti İdâre-i Umûmiyye", "kurum": "Dâhiliye Nezâreti", "donem": "1914-1922", "aciklama": "I. Dünya Savaşı ve Mütareke dönemi genel idare evrakı."},
    "DH.SN.M": {"ad": "Dâhiliye Sicill-i Nüfûs Tahrîrât Müdîriyeti", "kurum": "Dâhiliye Nezâreti", "donem": "19.-20. yy", "aciklama": "Nüfus kayıt ve istatistik yazışmaları."},
    "DH.EUM.SSM": {"ad": "Dâhiliye Emniyet-i Umûmiyye Seyrüsefer / Sicil", "kurum": "Dâhiliye Nezâreti", "donem": "1909-1922", "aciklama": "Emniyet-i Umûmiyye özel şube yazışmaları."},
}
for _k, _v in _LM_V1_BOA_FONLAR.items():
    BOA_FONLAR.setdefault(_k, _v)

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


_BOA_FOLD_MAP = str.maketrans("İiıŞşÇçĞğÖöÜü", "IIISSCCGGOOUU")


def resolve_boa_fon(text_or_filename: str) -> List[Dict[str, str]]:
    if not text_or_filename:
        return []
    norm = text_or_filename.translate(_BOA_FOLD_MAP).upper()
    hits = []
    seen = set()
    # Önce uzun noktalı fon kodlarını tara (A.DVNS.MHM.d, A.MKT.MHM vb.)
    for code in sorted(BOA_FONLAR.keys(), key=len, reverse=True):
        code_up = code.translate(_BOA_FOLD_MAP).upper()
        left = r"(?<![A-Z0-9.])" if len(code_up) <= 2 else r"(?<![A-Z0-9])"
        pat = left + re.escape(code_up) + r"(?![A-Z0-9])"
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
