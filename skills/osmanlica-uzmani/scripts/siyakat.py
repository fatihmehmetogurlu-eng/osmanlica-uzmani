#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Siyakat Sayıları - Siyâkat Rehberi
============================
Osmanlı arşiv belgelerindeki (defterler, muhasebe kayıtları, tahrir ve maliye
evrakı) SİYAKAT rakamlarını çözmek / yazmak için referans uygulama.

Bu modül, Siyâkat Rehberi'ın "Siyakat Sayıları" Flutter uygulamasındaki
(kaynak-uygulama/lib/main.dart -> SiyakatLogic) algoritmanın BİREBİR Python
portudur ve buna ek olarak TERS yönde çözümleyici (işaret dizisi -> sayı)
ile dil bilgisi (gramer) denetimi içerir.

Bağımlılık YOKTUR (yalnızca Python 3.8+ standart kütüphanesi).
ChatGPT Code Interpreter, Gemini kod yürütme, Claude kod aracı, Grok vb.
ortamlarda doğrudan çalışır.

Komut satırı:
    python siyakat.py yaz 125125
    python siyakat.py coz 100 5 20000 100 5 20
    python siyakat.py coz "10 + merremieelf"
    python siyakat.py test

Terimler:
    "dizi"  : Siyakat işaretlerinin YAZIM sırası. İlk eleman EN SAĞDAKİ
              işarettir (Osmanlıca gibi sağdan sola yazılır).
    "işaret": assets/sayilar/<işaret>.png görsellerinden biri.
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Sequence, Union


def _resolve_kok() -> Path:
    here = Path(__file__).resolve().parent
    candidates = []
    env_dir = os.environ.get("OSMANLICA_SIYAKAT_DIR", "").strip()
    if env_dir:
        candidates.append(Path(env_dir))
    candidates.extend([
        here.parent,                                              # standalone skill / repo
        here.parent / "static" / "siyakat",                       # web_app / Docker (/app/static/siyakat)
        here.parent.parent / "siyakat-sayilari-zafer-sik",        # ${OSMANLICA_HOME}/{osmanlica-uzmani,web_app}/scripts
        Path("/data/siyakat-sayilari-zafer-sik"),                 # Docker volume mount
        Path("${OSMANLICA_HOME}/siyakat-sayilari-zafer-sik"),  # ~/.gemini/config/skills/osmanlica-uzmani/scripts
    ])
    for c in candidates:
        if (c / "assets" / "sayilar").exists():
            return c
    return here.parent


KOK = _resolve_kok()
GORSEL_KLASORU = KOK / "assets" / "sayilar"
DATA_KLASORU = KOK / "data"

MERREMIEELF = "merremieelf"          # "merre mie elf"  = 100.000 kere  (x 100.000)
MERREMIEELF_DEGER = 100_000
# >= 100 milyar sayılarda kullanılan büyük çarpan etiketleri (uygulamadaki "etiket")
BUYUK_ETIKETLER = {
    "1000000": 1_000_000,
    "10000000": 10_000_000,
    "100000000": 100_000_000,
    "1000000000": 1_000_000_000,
}
MAKS_SAYI = 10 ** 15 - 1  # Uygulamanın tasarlandığı üst sınır: 999 trilyon ...

BIRLER = [k for k in range(1, 10)]
ONLAR = [k * 10 for k in range(1, 10)]
YUZLER = [k * 100 for k in range(1, 10)]
TEMEL_KUCUK = set(BIRLER + ONLAR + YUZLER)                      # 1..900
BIN_FORMLARI = {k * 1000 for k in BIRLER + ONLAR + YUZLER}       # 1.000 .. 900.000


# ---------------------------------------------------------------------------
# 1) TÜRKÇE OKUNUŞ  (uygulamadaki trOku'nun birebir portu)
# ---------------------------------------------------------------------------
def tr_oku(n: int) -> str:
    """Sayının Türkçe okunuşu. Uygulamadaki biçim korunmuştur (ör. 'DörtYüz')."""
    if n == 0:
        return "Sıfır"
    b = ["", "Bir", "İki", "Üç", "Dört", "Beş", "Altı", "Yedi", "Sekiz", "Dokuz"]
    o = ["", "On", "Yirmi", "Otuz", "Kırk", "Elli", "Altmış", "Yetmiş", "Seksen", "Doksan"]
    s = ["", "Bin", "Milyon", "Milyar", "Trilyon", "Katrilyon"]
    res, step, temp = "", 0, n
    while temp > 0:
        g = temp % 1000
        if g > 0:
            h, t, u = g // 100, (g % 100) // 10, g % 10
            gr = ""
            if h > 0:
                gr += ("" if h == 1 else b[h]) + "Yüz "
            if t > 0:
                gr += o[t] + " "
            if u > 0 and not (step == 1 and g == 1):
                gr += b[u] + " "
            res = f"{gr}{s[step]} {res}"
        temp //= 1000
        step += 1
    return res.strip()


def tr_oku_duzgun(n: int) -> str:
    """Boşlukları düzeltilmiş okunuş: 'DörtYüz' -> 'Dört Yüz'."""
    return re.sub(r"(\S)Yüz", r"\1 Yüz", tr_oku(n))


# ---------------------------------------------------------------------------
# 2) SAYI -> SİYAKAT DİZİSİ  (uygulamadaki siyakatParcala'nın birebir portu)
# ---------------------------------------------------------------------------
def _hut_motoru(deger: int, carpan: int) -> List[str]:
    """Üç haneli bir grubu Siyakat sırasına dizer: YÜZLER, BİRLER, ONLAR.
    carpan=1000 ise grubun SON işareti 'bin' formuna çevrilir (x1000)."""
    res: List[int] = []
    h, rem = deger // 100, deger % 100
    u, t = rem % 10, rem // 10
    if h > 0:
        res.append(h * 100)
    if u > 0:
        res.append(u)
    if t > 0:
        res.append(t * 10)
    if res and carpan > 1:
        # 101 bin, 201 bin ... 901 bin: (100 + 1 + 1000) özel durumu
        if carpan == 1000 and h > 0 and t == 0 and u == 1:
            res.append(carpan)
        else:
            res[-1] = res[-1] * carpan
    return [str(x) for x in res]


def _temel_tahlil(num: int) -> List[str]:
    seg: List[str] = []
    bin_, bir = num // 1000, num % 1000
    if bin_ > 0:
        seg += _hut_motoru(bin_, 1000)
    if bir > 0:
        seg += _hut_motoru(bir, 1)
    return seg


def siyakat_parcala(n: int) -> List[str]:
    """Sayıyı Siyakat işaret dizisine çevirir (ilk eleman = en sağdaki işaret)."""
    if n < 0:
        raise ValueError("Negatif sayı Siyakat ile yazılmaz.")
    if n == 0:
        return []
    bolen, etiket = 1, ""
    if n >= 100_000_000_000_000:
        bolen, etiket = 1_000_000_000, "1000000000"
    elif n >= 10_000_000_000_000:
        bolen, etiket = 100_000_000, "100000000"
    elif n >= 1_000_000_000_000:
        bolen, etiket = 10_000_000, "10000000"
    elif n >= 100_000_000_000:
        bolen, etiket = 1_000_000, "1000000"
    if bolen > 1:
        q, r = divmod(n, bolen)
        dizi = _temel_tahlil(q) + [etiket]
        if r > 0:
            dizi += siyakat_parcala(r)
        return dizi
    if n >= 1_000_000:
        q_mil, r_mil = divmod(n, MERREMIEELF_DEGER)
        dizi = _temel_tahlil(q_mil) + [MERREMIEELF]
        if r_mil > 0:
            dizi += _temel_tahlil(r_mil)
        return dizi
    return _temel_tahlil(n)


# ---------------------------------------------------------------------------
# 3) SİYAKAT DİZİSİ -> SAYI  (ters çözümleyici + gramer denetimi)
# ---------------------------------------------------------------------------
Isaret = Union[str, int]

_ESANLAMLI = {
    "merremieelf": MERREMIEELF, "merre mie elf": MERREMIEELF, "merra mie elf": MERREMIEELF,
    "merreimieelf": MERREMIEELF, "mme": MERREMIEELF, "merre-i mie elf": MERREMIEELF,
    "4 a": "4", "4a": "4", "4_alt": "4", "4-alt": "4", "4alt": "4",
}


def isaret_normallestir(x: Isaret) -> str:
    """'1.000', '1,000', 1000, 'merre mie elf', '4 a' gibi yazımları kanonik işaret adına çevirir."""
    s = str(x).strip().lower().replace(".png", "")
    if s in _ESANLAMLI:
        return _ESANLAMLI[s]
    s2 = re.sub(r"[.\s,_']", "", s)
    if s2 in _ESANLAMLI:
        return _ESANLAMLI[s2]
    if not s2.isdigit():
        raise ValueError(f"Tanınmayan Siyakat işareti: {x!r}")
    return str(int(s2))


def diziyi_ayristir(metin: str) -> List[str]:
    """'100 + 5 + 20000', '100, 5, 20000', '[100][5][20000]' gibi metinleri listeye çevirir."""
    metin = metin.replace("merre mie elf", "merremieelf").replace("merra mie elf", "merremieelf")
    parcalar = [p for p in re.split(r"[\s,+\[\]|;/\-–—]+", metin) if p]
    return [isaret_normallestir(p) for p in parcalar]


@dataclass
class CozumSonucu:
    sayi: int
    dizi: List[str]
    kanonik_dizi: List[str]
    kanonik_mi: bool
    uyarilar: List[str] = field(default_factory=list)
    okunus: str = ""

    def sozluk(self) -> dict:
        return {
            "sayi": self.sayi,
            "sayi_noktali": f"{self.sayi:,}".replace(",", "."),
            "okunus": self.okunus,
            "girilen_dizi": self.dizi,
            "kanonik_dizi": self.kanonik_dizi,
            "kanonik_mi": self.kanonik_mi,
            "uyarilar": self.uyarilar,
        }


def _sinif(v: int) -> str:
    if v in YUZLER:
        return "yuz"
    if v in BIRLER:
        return "bir"
    if v in ONLAR:
        return "on"
    return "?"


def siyakat_coz(dizi: Union[str, Iterable[Isaret]]) -> CozumSonucu:
    """Siyakat işaret dizisini (sağdan sola yazım sırasıyla) sayıya çevirir.

    Kurallar (uygulamanın algoritmasının tersi):
      * 1..900 işaretleri 'bekleyen grup'a toplanır  (YÜZ + BİR + ON sırası).
      * BİN formu (k x 1000):  bekleyen grup + k, x1000 olur.
        İstisna: '1000' işareti bekleyen bir grubun ardından gelirse (ör. 100, 1, 1000
        = 101 bin) yalnızca çarpan görevi görür: grup x 1000.
      * merre mie elf (x100.000): o ana kadarki BÜTÜN kesim (bin'ler dahil) x100.000.
      * 1000000 / 10000000 / 100000000 / 1000000000 etiketleri: kesim >= 100.000 ise
        kesimin tamamını o değerle çarpar (>=100 milyar sayılar). Kesim boşsa veya
        küçükse, uygulamanın görsellerindeki gibi '(10|100|1000|10000) + merre mie elf'
        BİTİŞİK formu olarak yorumlanır.
      * 2.000.000 gibi diğer büyük görseller de bitişik form kabul edilir:
        V = k x 100.000  ->  (kesim + bekleyen + k) x 100.000.
    Sonuç, siyakat_parcala ile yeniden kodlanır; girilen dizi kanonik yazımdan
    farklıysa uyarı verilir (yanlış bölütleme / okuma ihtimali!).
    """
    if isinstance(dizi, str):
        isaretler = diziyi_ayristir(dizi)
    else:
        isaretler = [isaret_normallestir(x) for x in dizi]
    if not isaretler:
        raise ValueError("Boş dizi.")

    uyarilar: List[str] = []
    toplam = 0      # büyük çarpanlarla kapanmış kesimler
    kesim = 0       # son büyük çarpandan beri (bin'ler kapanmış)
    bekleyen = 0    # son bin formundan beri (1..900 işaretleri)
    grup_siniflari: List[str] = []
    sira = {"yuz": 0, "bir": 1, "on": 2}

    def grup_kapat():
        grup_siniflari.clear()

    for i, s in enumerate(isaretler):
        konum = f"{i + 1}. işaret ({s})"
        if s == MERREMIEELF:
            if kesim + bekleyen == 0:
                uyarilar.append(f"{konum}: merre mie elf'ten önce sayı yok; 100.000 kabul edildi.")
                kesim = MERREMIEELF_DEGER
            else:
                kesim = (kesim + bekleyen) * MERREMIEELF_DEGER
            bekleyen = 0
            toplam += kesim
            kesim = 0
            grup_kapat()
            continue

        v = int(s)
        if v in TEMEL_KUCUK:
            c = _sinif(v)
            if c in grup_siniflari:
                uyarilar.append(f"{konum}: aynı grupta ikinci bir '{c}' işareti var -> bitişik yazımda yanlış bölütleme olabilir.")
            elif grup_siniflari and sira[c] < sira[grup_siniflari[-1]]:
                uyarilar.append(f"{konum}: grup içi sıra bozuk (beklenen YÜZ -> BİR -> ON). Bağlantı çizgisi rakam sanılmış olabilir.")
            grup_siniflari.append(c)
            bekleyen += v
            continue

        if v in BIN_FORMLARI:
            k = v // 1000
            if k == 1 and bekleyen > 0:
                if bekleyen % 10 != 1 or bekleyen < 100:
                    uyarilar.append(f"{konum}: 'elf' (1000) çarpanı olağan dışı bir grubun ardında ({bekleyen}).")
                kesim += bekleyen * 1000
            else:
                c = _sinif(k)
                if c in grup_siniflari:
                    uyarilar.append(f"{konum}: bin formunun tabanı ({k}) grupta zaten bulunan bir '{c}' ile çakışıyor.")
                elif grup_siniflari and sira[c] < sira[grup_siniflari[-1]]:
                    uyarilar.append(f"{konum}: bin formunun tabanı ({k}) grup içi sırayı bozuyor.")
                kesim += (bekleyen + k) * 1000
            bekleyen = 0
            grup_kapat()
            continue

        if s in BUYUK_ETIKETLER and kesim + bekleyen >= 100_000:
            kesim = (kesim + bekleyen) * BUYUK_ETIKETLER[s]
            toplam += kesim
            kesim = bekleyen = 0
            grup_kapat()
            continue

        if v >= 1_000_000 and v % MERREMIEELF_DEGER == 0 and v // MERREMIEELF_DEGER < 1_000_000:
            k = v // MERREMIEELF_DEGER
            uyarilar.append(
                f"{konum}: bitişik büyük form olarak yorumlandı = {' + '.join(_temel_tahlil(k))} + merre mie elf."
            )
            kesim = (kesim + bekleyen + k) * MERREMIEELF_DEGER
            toplam += kesim
            kesim = bekleyen = 0
            grup_kapat()
            continue

        raise ValueError(f"{konum}: Siyakat işareti olarak tanımlı değil.")

    sayi = toplam + kesim + bekleyen
    kanonik = siyakat_parcala(sayi)
    kanonik_mi = kanonik == isaretler
    if not kanonik_mi:
        uyarilar.append(
            "Girilen dizi uygulamanın kanonik yazımından farklı. Kanonik: "
            + " + ".join(kanonik) + "  -> okumayı/bölütlemeyi yeniden kontrol edin."
        )
    return CozumSonucu(sayi, isaretler, kanonik, kanonik_mi, uyarilar, tr_oku_duzgun(sayi))


# ---------------------------------------------------------------------------
# 4) YARDIMCILAR
# ---------------------------------------------------------------------------
def gorsel_yolu(isaret: Isaret) -> Path:
    return GORSEL_KLASORU / f"{isaret_normallestir(isaret)}.png"


def isaret_katalogu_yukle() -> list:
    katalog_yolu = DATA_KLASORU / "isaretler.json"
    if not katalog_yolu.exists():
        raise FileNotFoundError("Siyâkat işaret kataloğu bu pakete dahil değil: data/isaretler.json")
    veri = json.loads(katalog_yolu.read_text(encoding="utf-8"))
    if isinstance(veri, dict):
        return veri.get("isaretler", [])
    return veri if isinstance(veri, list) else []


def yaz(n: int) -> dict:
    dizi = siyakat_parcala(n)
    harita = [
        {"isaret": d, "dosya": str(gorsel_yolu(d)) if gorsel_yolu(d).is_file() else None}
        for d in dizi
    ]
    eksik = [h["isaret"] for h in harita if h["dosya"] is None]
    herhangi_biri_var = any(h["dosya"] is not None for h in harita)
    return {
        "sayi": n,
        "sayi_noktali": f"{n:,}".replace(",", "."),
        "okunus": tr_oku_duzgun(n),
        "siyakat_dizisi_sagdan_sola": dizi,
        "soldan_saga_gorunum": list(reversed(dizi)),
        "gorseller": [h["dosya"] for h in harita] if herhangi_biri_var else [],
        "gorsel_haritasi": harita,
        "eksik_gorseller": eksik,
    }


def _decode_ledger_value(item: Union[int, str, Sequence[str]]) -> int:
    if isinstance(item, bool):
        raise ValueError("Boolean değer siyâkat kalemi olamaz.")
    if isinstance(item, int):
        if item < 0:
            raise ValueError(f"Negatif siyâkat kalemi kabul edilmez: {item}")
        return item
    if isinstance(item, str):
        stripped = item.strip()
        if not stripped:
            raise ValueError("Boş siyâkat kalemi.")
        if re.fullmatch(r"\d+", stripped) or re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", stripped):
            return int(re.sub(r"\D", "", stripped))
        if re.fullmatch(r"\d+[.,]\d+", stripped):
            raise ValueError(f"Belirsiz ondalıklı/geçersiz siyâkat sayı biçimi: {stripped}")
        return siyakat_coz(stripped).sayi
    if isinstance(item, (list, tuple)):
        return siyakat_coz(item).sayi
    raise ValueError(f"Desteklenmeyen siyâkat kalem türü: {type(item).__name__}")


_SIYAKAT_CONFUSION_PAIRS = (
    (2, 3), (3, 2), (4, 40), (40, 4), (6, 7), (7, 6),
    (20, 30), (30, 20), (40, 50), (50, 40),
    (200, 300), (300, 200), (600, 700), (700, 600),
)


def yekun_dogrula(
    kalemler: Sequence[Union[int, str, Sequence[str]]],
    beyan_edilen_yekun: Union[int, str, Sequence[str]],
    birim: str = "akçe",
) -> dict:
    """
    Maliye/tahrir/tereke defterlerindeki Siyâkat kalemlerinin toplamını beyan edilen
    'yekûn' değeriyle doğrular. Fark varsa tek-kalemlik basamak kayması (x10/x100/x1000)
    ve yaygın Siyâkat paleografik karışıklıklarını (2<->3, 4<->40, 6<->7 vb.) tarar.
    """
    if not kalemler:
        raise ValueError("En az bir siyâkat kalemi verilmelidir.")

    cozulmus_kalemler = []
    for idx, raw in enumerate(kalemler, start=1):
        val = _decode_ledger_value(raw)
        cozulmus_kalemler.append({"sira": idx, "ham": raw, "deger": val})

    hedef = _decode_ledger_value(beyan_edilen_yekun)
    hesaplanan = sum(k["deger"] for k in cozulmus_kalemler)
    fark = hedef - hesaplanan
    uyumlu = (fark == 0)

    olasi_hatalar = []
    if not uyumlu:
        for k in cozulmus_kalemler:
            val = k["deger"]
            beklenen_val = val + fark
            nedenler = []
            if beklenen_val >= 0:
                # 1) 10/100/1000 katı (elf ekleme/düşürme veya basamak kayması)
                for carpan in (10, 100, 1000):
                    if val > 0 and (beklenen_val == val * carpan or val == beklenen_val * carpan):
                        nedenler.append(f"basamak_kaymasi_x{carpan}")
                # 2) Yaygın siyâkat rakam karışıklıkları (yalnızca kalemin kanonik işaretlerinde `a` varsa!)
                item_signs = set(siyakat_parcala(val)) if val > 0 else set()
                for a, b in _SIYAKAT_CONFUSION_PAIRS:
                    if (b - a) == fark and str(a) in item_signs:
                        nedenler.append(f"siyakat_karisikligi_{a}_ve_{b}")
                # 3) Onluk/birlik/yüzlük tek işaret farkı (ör. ±1, ±10, ±100, ±1000)
                if abs(fark) in (1, 10, 100, 1000, 10000):
                    nedenler.append("tek_basamak_farki")
            if nedenler:
                olasi_hatalar.append({
                    "sira": k["sira"],
                    "mevcut_deger": val,
                    "onerilen_deger": beklenen_val,
                    "gerekceler": nedenler,
                })

    return {
        "uyumlu": uyumlu,
        "birim": birim,
        "kalem_sayisi": len(cozulmus_kalemler),
        "hesaplanan_toplam": hesaplanan,
        "beyan_edilen_yekun": hedef,
        "fark": fark,
        "kalemler": cozulmus_kalemler,
        "olasi_hatali_kalemler": olasi_hatalar,
    }


def _test() -> int:
    ornekler_yolu = DATA_KLASORU / "ornekler.json"
    if not ornekler_yolu.is_file():
        print("Test verisi bu pakete dahil değil: data/ornekler.json", file=sys.stderr)
        return 2
    veri = json.loads(ornekler_yolu.read_text(encoding="utf-8"))
    hata = 0
    for o in veri["ornekler"]:
        n = int(o["sayi"])
        if siyakat_parcala(n) != o["siyakat"]:
            hata += 1
            print("PARCALA HATA", n, siyakat_parcala(n), o["siyakat"])
        if tr_oku(n) != o["okunus"]:
            hata += 1
            print("OKUNUS HATA", n)
        c = siyakat_coz(o["siyakat"])
        if c.sayi != n or not c.kanonik_mi:
            hata += 1
            print("COZ HATA", n, c.sayi, c.uyarilar)
    eksik = [d for o in veri["ornekler"] for d in o["siyakat"] if not (GORSEL_KLASORU / f"{d}.png").exists()]
    if eksik:
        hata += 1
        print("EKSIK GORSEL", sorted(set(eksik)))
    print(f"{veri['adet']} altın örnek denendi, hata: {hata}")
    return 1 if hata else 0


def main(argv: Sequence[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) < 2 or argv[1] in {"-h", "--help", "yardim"}:
        print(__doc__)
        return 0
    komut, args = argv[1], argv[2:]
    if komut == "yaz":
        for a in args:
            print(json.dumps(yaz(int(re.sub(r"\D", "", a))), ensure_ascii=False, indent=2))
        return 0
    if komut == "coz":
        sonuc = siyakat_coz(" ".join(args))
        print(json.dumps(sonuc.sozluk(), ensure_ascii=False, indent=2))
        return 0
    if komut == "yekun":
        if len(args) < 2:
            print("Kullanım: python siyakat.py yekun <kalem1> <kalem2> ... --yekun <toplam>")
            return 2
        if "--yekun" in args:
            yi = args.index("--yekun")
            kalem_args = args[:yi]
            yekun_arg = args[yi + 1] if yi + 1 < len(args) else ""
        else:
            kalem_args = args[:-1]
            yekun_arg = args[-1]
        print(json.dumps(yekun_dogrula(kalem_args, yekun_arg), ensure_ascii=False, indent=2))
        return 0
    if komut == "test":
        return _test()
    print(f"Bilinmeyen komut: {komut}  (yaz | coz | yekun | test)")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
