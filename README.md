# Osmanlıca Uzmanı (v2.4.2.3)

**Osmanlıca Uzmanı**, kendi yapay zekâ modelinizle (Antigravity, Codex, Claude Code veya MCP destekli diğer istemcilerle) Osmanlı Türkçesi arşiv belgelerini, matbu metinleri ve el yazmalarını yüksek disiplinle okumanızı, transkribe etmenizi ve tarihsel olarak doğrulamanızı sağlayan açık kaynaklı bir uzmanlık becerisi ve yerel araç setidir.

> **Ek ücretli API gerekmez:** Kendi yapay zekâ uygulamanızın mevcut modelini kullanır. Tüm sözlük, rasm, yer adı, siyâkat, ebced ve takvim doğrulamaları **bilgisayarınızda tamamen çevrimdışı** çalışır.

---

## Hangi Belgeleri Okuyabilir?

- **Rik'a** (arşiv yazışmaları, arzuhal, mektup, tezkire, buyruldu)
- **Divanî / Celî Divanî** (ferman, berat, hüküm, nişan)
- **Siyâkat** (maliye, tahrir ve evkâf defterleri — matematiksel siyâkat sayı çözümleyici ile)
- **Ta'lîk / Nesta'lîk** (şer'iyye sicilleri, fetva, kadı ilâmı)
- **Nesih** (hatt-ı hümâyûn, vakfiye, yazma eserler)
- **Matbu** (19.–20. yüzyıl Osmanlı gazete, mecmua, kitap ve resmî formları)
- **Karma hatlı belgeler** (ana metin, üst buyruldu, derkenar ve mühür ayrı etiketlenerek)

## Kimler Kullanabilir?

Tarihçiler, arşiv araştırmacıları, ilahiyat/edebiyat öğrencileri, soy ağacı/tapu kaydı inceleyenler ve Osmanlıca belge okumak isteyen herkes.

---

## Tek Komutla Kurulum

### 1. Antigravity ile Kurulum
Antigravity sohbetine şu cümleyi yazmanız yeterlidir:
> `https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani adresindeki Osmanlıca Uzmanı becerisini kur ve çalıştığını doğrula.`

veya terminalde doğrudan:
```bash
python3 kurulum.py --client antigravity
```

### 2. Codex ve Claude Code ile Kurulum

Codex kurulumu için Python 3.11+ önerilir. Python 3.9/3.10 ile mevcut TOML ayarlarını doğrulamak için kurucuyu çalıştıran izole Python ortamında `tomli` bulunmalıdır.

```bash
# Codex (~/.codex/skills + ~/.codex/config.toml)
python3 kurulum.py --client codex

# Claude Code (~/.claude/skills + ~/.claude.json)
python3 kurulum.py --client claude

# Tüm desteklenen istemcilere birlikte kurulum
python3 kurulum.py --client all

# Çevrimdışı yerel veritabanı dosyasıyla kurulum
python3 kurulum.py --db-source /yol/osmanlica_public_kb.db.gz
```
`kurulum.py` sistem Python'ına dokunmadan `~/.osmanlica-uzmani/.venv` içinde izole ortam kurar, görüntü/PDF bağımlılıklarını (`Pillow`, `NumPy`, `OpenCV`, `PyMuPDF`) yükler, GitHub Release üzerinden açık bilgi bankasını indirip **SHA-256** ve `PRAGMA quick_check` ile doğrular, mevcut diğer skill/MCP ayarlarınızı ve varsa özel kurulumlarınızı korur.

### 3. ChatGPT ile Kullanım
ChatGPT'de yerel dosya sistemi üzerinden otomatik GitHub skill kurulumu her hesapta desteklenmez. ChatGPT için desteklenen yöntemler [docs/KURULUM_CHATGPT.md](docs/KURULUM_CHATGPT.md) dosyasında ayrıntılı olarak açıklanmıştır.

---

## Kullanıcı Kendi Yapay Zekâ Modelini Nasıl Kullanır?

Osmanlıca Uzmanı ayrı bir yapay zekâ API anahtarı istemez. Kendi kullandığınız yapay zekâ (Gemini, Claude, GPT/Codex vb.) görseli okur; bu paketteki `SKILL.md` 11 aşamalı okuma metodolojisini uygular ve **8 yerel MCP aracını** (`bilgi_bankasi_ara`, `yer_adi_ara`, `rasm_ara`, `ibare_ara`, `olcu_sikke_fon_ara`, `siyakat_coz`, `ebced_hesapla`, `takvim_cevir`) çağırarak okumayı doğrular.

## İnternet Olmadan Hangi Özellikler Çalışır?

- **90.456** doğrulanmış açık sözlük (38.361 anlamlı) ve açık derlemde tanıklanmış Osmanlıca kelime kaydı
- **8.320** Osmanlıca ibare ve kalıp
- **127.019** tarihî Osmanlı yer adı
- **158.293** Osmanlıca bigram + **58.582** kelime frekansı + **51.396** Latin bigram *(tamamı doğrulanmış açık lisanslı ve 19. yy kamu malı derlemlerden sıfırdan üretilmiştir)*
- **2.036** diplomatik kalıp, **101** siyâkat işareti, **79** BOA fon kodu, **63** morfoloji ek kuralı, ölçü/sikke/ricâl tabloları
- Tüm görsel iyileştirme, satır bölme, rasm, morfoloji, tarihsel tutarlılık, siyâkat, ebced ve takvim araçları

*(Yalnızca geniş ansiklopedik sözlük açıklaması için sunulan isteğe bağlı `https://lugatim.com/s/<kelime>` bağlantısı tarayıcınızda internet gerektirir.)*

---

## Görsel veya PDF Nasıl Okutulur?

Belge görselinizi (JPG/PNG) veya PDF dosyanızı yapay zekâ sohbetinize yükleyip şunu yazın:
> `Bu Osmanlıca belgeyi Osmanlıca Uzmanı becerisiyle satır satır oku, transkripsiyonunu, günümüz Türkçesine sadeleştirmesini ve diplomatik notlarını ver.`

Daha fazla örnek için: [docs/ORNEK_KULLANIM.md](docs/ORNEK_KULLANIM.md)

---

## Güncelleme, Kaldırma ve Sorun Giderme

- **Güncelleme:** `python3 kurulum.py --update`
- **Kaldırma:** `python3 kurulum.py --uninstall` *(diğer skill ve MCP ayarlarınız korunur)*
- **Sorun Giderme:**
  - *Python sürüm hatası:* Python 3.9 veya üzeri gerekir (`python3 --version`).
  - *Görüntü işleme paketleri:* `kurulum.py` varsayılan olarak Pillow, NumPy, OpenCV ve PyMuPDF bağımlılıklarını yalnızca izole `.venv` içine kurar; gerekirse `--skip-pip` ile atlanabilir.
  - *Kurulum yarıda kalırsa:* `kurulum.py` önceki geçerli kurulumu ve MCP yapılandırmasını otomatik olarak geri yükler (rollback).

## Lisans ve Açık Veri Bildirimleri

- **Yazılım Kodu:** [LICENSE](LICENSE) (MIT Lisansı).
- **Açık Bilgi Bankası (`osmanlica_public_kb.db.gz`):** Ayrı veri lisanslarına tabidir (CC BY-SA 4.0, Apache-2.0, MIT ve tarihî yer adları / HisTR için **CC BY-NC 4.0 — Ticari Olmayan Kullanım**). Ayrıntılar ve atıf bildirimleri için [LICENSE_NOTICES.md](LICENSE_NOTICES.md) dosyasına bakın.
