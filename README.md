# Osmanlıca Uzmanı (v3.0.0)

**Osmanlıca Uzmanı**, kendi yapay zekâ modelinizle (Antigravity, Codex, Claude Code veya MCP destekli diğer istemcilerle) Osmanlı Türkçesi arşiv belgelerini, matbu metinleri ve el yazmalarını yüksek disiplinle okumanızı, transkribe etmenizi ve tarihsel olarak doğrulamanızı sağlayan açık kaynaklı bir uzmanlık becerisi ve yerel araç setidir.

> **v3.0.0 yenilikleri:** İsteğe bağlı Helsinki Üniversitesi sinirsel Osmanlıca dil modeli katmanı (`ota-roberta-base`, `ota-roberta-base-kadisicilleri`, `ota-mdeberta-v3-base-ner`) — `metin_dogrula` içinde `sinirsel_ner` ve `sinirsel_sirala` (görsel-kanıt önceliği `MAX_NEURAL_LM_BONUS=6.0`, ticari olmayan akademik kullanım).

> **En iyi okuma sonucu Antigravity ile elde edilir:** Osmanlıca Uzmanı'ndan en yüksek doğruluğu ve en kapsamlı doğrulamayı almak için **Antigravity** önerilir.
>
> **En iyi sonucu almak için:**
> 1. **Kurulumu yapın:** `python3 kurulum.py --client antigravity` komutunu çalıştırın veya Antigravity sohbetinde doğrudan repo bağlantısıyla kurulum isteyin.
> 2. **Yüksek çözünürlüklü yerel dosya kullanın:** Belgeyi (`JPG`/`PNG`/`WEBP`/`PDF`) erişilebilir bir yerel klasörde bulundurun; böylece `belge_hazirla` ve `satir_bol` MCP araçları Sauvola kâğıt temizleme, eğri satır düzleştirme ve satır bazlı kesit büyütmeyi otomatik uygulayabilir.
> 3. **Güçlü bir çok-kipli (vision) model seçin:** Özellikle sıkışık **Rik'a**, **Divanî** ve **Siyâkat** el yazmalarında en iyi sonuç için istemcinizdeki en güçlü görsel anlama modelini tercih edin.
> 4. **Beceriyi açıkça tetikleyin:** Sohbette `/osmanlica-uzmani` yazın veya *"Osmanlıca Uzmanı becerisiyle satır satır oku, tarih/yer adı ve rasm doğrulaması yap"* şeklinde talebinizi belirtin.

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

# İsteğe bağlı yerel HTR (Azra) + Helsinki sinirsel dil modeli ortamıyla (.venv_htr, Python 3.10+)
python3 kurulum.py --client antigravity --with-htr
```

### 2. Codex ve Claude Code ile Kurulum
```bash
# Codex (~/.codex/skills + ~/.codex/config.toml)
python3 kurulum.py --client codex

# Claude Code (~/.claude/skills + ~/.claude.json)
python3 kurulum.py --client claude

# Tüm desteklenen istemcilere birlikte kurulum
python3 kurulum.py --client all

# İsteğe bağlı .venv_htr (Azra HTR + Helsinki sinirsel LM, Python 3.10+) tüm istemcilerde çalışır:
python3 kurulum.py --client codex --with-htr     # veya --client claude / antigravity / all

# Çevrimdışı yerel veritabanı dosyasıyla kurulum
python3 kurulum.py --db-source /yol/osmanlica_public_kb.db.gz
```
`kurulum.py` sistem Python'ına dokunmadan `~/.osmanlica-uzmani/.venv` içinde izole ortam kurar, görüntü/PDF bağımlılıklarını (`Pillow`, `NumPy`, `OpenCV`, `PyMuPDF`) yükler, GitHub Release üzerinden açık bilgi bankasını indirip **SHA-256** ve `PRAGMA quick_check` ile doğrular, mevcut diğer skill/MCP ayarlarınızı ve varsa özel kurulumlarınızı korur.

### 3. ChatGPT ile Kullanım
ChatGPT'de yerel dosya sistemi üzerinden otomatik GitHub skill kurulumu her hesapta desteklenmez. ChatGPT için desteklenen yöntemler [docs/KURULUM_CHATGPT.md](docs/KURULUM_CHATGPT.md) dosyasında ayrıntılı olarak açıklanmıştır.

---

## Kullanıcı Kendi Yapay Zekâ Modelini Nasıl Kullanır?

Osmanlıca Uzmanı ayrı bir yapay zekâ API anahtarı istemez. Kendi kullandığınız yapay zekâ (Gemini, Claude, GPT/Codex vb.) görseli okur; bu paketteki `SKILL.md` okuma metodolojisini uygular ve **16 yerel MCP aracını** (`belge_hazirla`, `satir_bol`, `bolge_yakinlastir`, `metin_dogrula`, `rasm_ara`, `satir_rasm_coz`, `duzeltme_kaydet`, `gorsel_kelime_ara`, `satir_htr_oku`, `bilgi_bankasi_ara`, `yer_adi_ara`, `ibare_ara`, `olcu_sikke_fon_ara`, `siyakat_coz`, `ebced_hesapla`, `takvim_cevir`) çağırarak okumayı doğrular.

## İnternet Olmadan Hangi Özellikler Çalışır?

- **380.637** açık sözlük ve açık derlemde tanıklanmış kelime kaydı (**110.251** benzersiz Arap harfli yazılış, **69.174** doğrulanmış Latin transkripsiyon, **40.166** doğrudan sözlük anlamı + **29.892** çekim formu)
- **38.760** Osmanlıca ibare ve kalıp
- **130.591** tarihî Osmanlı yer adı
- **164.679** Osmanlıca bigram + **1.248.966** Latin bigram + **1.154.893** Latin trigram + **97.423** dönemsel kelime frekansı (`ppm`) *(tamamı doğrulanmış açık lisanslı ve 19. yy kamu malı derlemlerden sıfırdan üretilmiştir)*
- **2.036** diplomatik kalıp, **101** siyâkat işareti, **79** BOA fon kodu, **63** morfoloji ek kuralı, ölçü/sikke/ricâl tabloları
- Tüm görsel iyileştirme (`WEBP`, `JPG`, `PNG`, `PDF`), satır bölme/sayfalama, güvenli çalışma alanı kısıtlaması, hat türüne duyarlı `v2.5.2` rasm, morfoloji, tarihsel tutarlılık, siyâkat, ebced ve takvim araçları

*(Yalnızca geniş ansiklopedik sözlük açıklaması için sunulan isteğe bağlı `https://lugatim.com/s/<kelime>` bağlantısı tarayıcınızda internet gerektirir.)*

---

## Görsel veya PDF Nasıl Okutulur?

Belge görselinizi (`WEBP`, `JPG`, `PNG`) veya `PDF` dosyanızı yapay zekâ sohbetinize yükleyip şunu yazın:
> `Bu Osmanlıca belgeyi Osmanlıca Uzmanı becerisiyle satır satır oku, transkripsiyonunu, günümüz Türkçesine sadeleştirmesini ve diplomatik notlarını ver.`

> **Uzun, silik veya sıkışık belgeler için önemli ipucu:** Görseli yalnızca sohbete sürüklemek yerine belgenin bilgisayarınızdaki **yerel dosya yolunu** paylaşmanız özellikle önerilir (ör. `/Users/.../Desktop/belge.webp`). Böylece görsel sohbet arayüzünde küçültülmeden tam çözünürlükte işlenir; `belge_hazirla` ve `satir_bol` araçları Sauvola kâğıt temizleme, eğri satır düzleştirme ve satır satır kesit büyütme uygulayarak en yüksek okuma kalitesini sağlar. *(macOS Finder'da dosyanın üzerine sağ tıklayıp `Option (⌥)` tuşuna basılı tutarak **"Yol Adı Olarak Kopyala"** seçeneğini kullanabilirsiniz.)*

## Örnek Çözümleme Raporu (`ornekler/`)

Gerçek bir Osmanlı arşiv belgesinin tıpkıbasımı ve sistemin ürettiği **4 sayfalık akademik çözümleme ve latinizasyon raporu** [`ornekler/`](ornekler/) klasöründe yer almaktadır:

<p align="center">
  <img src="ornekler/Y.A.RES.00083.00078.001.jpg" width="320" alt="Y.A.RES.00083.00078.001 — Sadâret Tezkiresi">
</p>

- **Orijinal Belge (Tıpkıbasım):** [`ornekler/Y.A.RES.00083.00078.001.jpg`](ornekler/Y.A.RES.00083.00078.001.jpg)
- **4 Sayfalık Tam Çözümleme Raporu (PDF):** [`ornekler/Y.A.RES.00083.00078.001_cozumleme_raporu.pdf`](ornekler/Y.A.RES.00083.00078.001_cozumleme_raporu.pdf)
- **Diğer Örnekler ve Hızlı Doğrulama:** [`ornekler/README.md`](ornekler/README.md) · [`docs/ORNEK_KULLANIM.md`](docs/ORNEK_KULLANIM.md)

---

## Kraken, HTR ve Sinirsel Dil Modeli Stratejisi

1. **Varsayılan Motor OpenCV’dir:** OpenCV ve yerel sözlük/rasm motoru çekirdek kurulumda hafif, hızlı ve tamamen çevrimdışı çalışır.
2. **Kraken, Yerel HTR ve Helsinki Sinirsel LM Neden İsteğe Bağlıdır?**
   - **Lisans ayrımı:** Proje kodu MIT lisanslıdır; isteğe bağlı Helsinki Üniversitesi modelleri (`ota-roberta-base`, `ota-roberta-base-kadisicilleri`, `ota-mdeberta-v3-base-ner`) **CC BY-NC 4.0** (ticari olmayan akademik kullanım) lisanslıdır.
   - **Hafif çekirdek kurulum:** PyTorch, Transformers, Kraken ve model ağırlıkları birkaç GB disk/bellek gerektirir; bu nedenle yalnızca izole `.venv_htr` (`requirements-htr.txt`) ortamında isteğe bağlı olarak kurulur.
   - **Görsel-kanıt önceliği:** Çekirdek okuma ve rasm doğrulaması haricî ML katmanı olmadan da sorunsuz çalışır; sinirsel modeller yalnızca ek doğrulama sinyali olarak kullanılır.
3. **Kraken Kullanım Alanları:** Kurulu olduğunda özellikle Rik'a, Divanî ve Ta'lîk el yazmaları, eğri/sıkışık satırlar, çok sütunlu veya silik belgelerde gelişmiş satır bölütleme ve poligon maskeleme seçeneği sunar. OpenCV ve Kraken çıktıları gerektiğinde karşılaştırılarak doğrulanır.
4. **Yerel HTR ve Gizlilik Notu:** v3.0.0 ile Kraken ve `OttomanNLP/Azra-1-Mini-0.8b` isteğe bağlı `.venv_htr` (`requirements-htr.txt`) ortamında `satir_htr_oku` aracıyla yerel HTR olarak kullanılabilir. Yerel `feedback.db` ve `crops/` kesitleri yalnızca bilgisayarınızda tutulur (`uzman_onayi` varsayılan olarak `false`'tur); hassas arşiv görselleri `delete_correction()` / `purge_unapproved()` ile temizlenebilir.
5. **Hedef Mimari (Gelişmiş Akademik Okuma Modu):**
   ```text
   OpenCV + Kraken + Osmanlıca HTR modeli + kullanıcının GPT/Gemini/Claude modeli + sözlük, rasm ve isteğe bağlı sinirsel doğrulama
   ```
6. **Sonraki Geliştirme Hedefleri (v3.1+):**
   - Uzman onaylı, belge/defter bazında ayrılmış çok hatlı kör kıyaslama (benchmark) setleriyle CER/WER ölçümlerinin genişletilmesi
   - Doğrulanmış arşiv örnekleriyle açık lisanslı Osmanlıca HTR modellerinin ince ayar (fine-tuning) imkânlarının değerlendirilmesi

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
