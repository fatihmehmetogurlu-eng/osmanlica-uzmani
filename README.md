# Osmanlıca Uzmanı (v3.2.9)

**Osmanlıca Uzmanı**, kendi yapay zekâ modelinizle (Antigravity, Gemini, ChatGPT, Codex, Claude Code veya MCP destekli diğer istemcilerle) Osmanlı Türkçesi arşiv belgelerini, matbu metinleri ve el yazmalarını yüksek disiplinle okumanızı, transkribe etmenizi ve tarihsel olarak doğrulamanızı sağlayan açık kaynaklı bir uzmanlık becerisi ve yerel araç setidir.

> **En iyi okuma sonucu Antigravity ile elde edilir:** Osmanlıca Uzmanı'ndan en yüksek doğruluğu ve en kapsamlı doğrulamayı almak için **Antigravity** önerilir.
>
> **En iyi sonucu almak için:**
> 1. **Kurulumu yapın:** `python3 kurulum.py --client antigravity` komutunu çalıştırın veya Antigravity sohbetinde doğrudan repo bağlantısıyla kurulum isteyin.
> 2. **Yüksek çözünürlüklü yerel dosya kullanın:** Belgeyi (`JPG`/`PNG`/`WEBP`/`PDF`) erişilebilir bir yerel klasörde bulundurun; böylece `belge_hazirla` ve `satir_bol` MCP araçları Sauvola kâğıt temizleme, eğri satır düzleştirme ve satır bazlı kesit büyütmeyi otomatik uygulayabilir.
> 3. **Güçlü bir çok-kipli (vision) model seçin:** Özellikle sıkışık **Rik'a**, **Divanî** ve **Siyâkat** el yazmalarında en iyi sonuç için istemcinizdeki en güçlü görsel anlama modelini tercih edin.
> 4. **Beceriyi açıkça tetikleyin:** Sohbette `/osmanlica-uzmani` yazın veya *"Osmanlıca Uzmanı becerisiyle satır satır oku, tarih/yer adı ve rasm doğrulaması yap"* şeklinde talebinizi belirtin.
> 5. **Ekstra okuma ve doğrulama gücü için `--with-htr` ekleyin *(İsteğe bağlı, önerilir)*:** Kurulumu `python3 kurulum.py --client antigravity --with-htr` ile yaptığınızda yerel Arap harfli el yazması HTR (`Azra-1-Mini-0.8b`), bağlamsal kelime sıralama (`ota-roberta-base` / `kadisicilleri`) ve tarihî kişi/yer/kurum tanıma (`ota-mdeberta-v3-base-ner`) devreye girer; özellikle zor el yazmalarında okuma ve doğrulama kalitesi belirgin biçimde artar. *(Disk kullanımı: izole `.venv_htr` ortamı macOS'ta ~850 MB / CUDA ile ~2,5–4 GB + 4 model kullanıldıkça tek tek iner, toplam ~4,9 GB → hepsi birlikte macOS'ta ~5,75 GB, CUDA'da ~7,5–9 GB. Helsinki modelleri yalnızca ticari olmayan akademik kullanım / `CC BY-NC 4.0` içindir.)*

> **Okuma Doğruluğu Nasıl Belirlenir? (Önemli Not):**
> Bu paket görsel ön-işleme (`belge_hazirla`), eğri satır bölütleme (`satir_bol`), 17 yerel MCP aracıyla rasm/sözlük/prosopografi/diplomatik doğrulama ve okuma disiplinini sağlar. **Ham karakter okuma (CER/WER) ise öncelikle istemcinizde seçtiğiniz çok-kipli (vision) modele (Gemini / Claude / GPT) veya isteğe bağlı `--with-htr` ile kurulan yerel HTR modeline (`Azra-1-Mini-0.8b` / `CHURRO-3B`) bağlıdır.** En iyi sonuç için güçlü bir vision modelini yerel dosya yolu ve (isteğe bağlı) `--with-htr` ile birlikte kullanın.

> **Son sürümler**
> - **`v3.2.9`** — Çekirdek doğruluk ve denetim düzeltmeleri: ölçülmemiş HTR güveni `None`, döngü kurtarma bayrakları, i’câm nokta koruyucu poligon maskesi ve YOLO RTL sütun sıralaması, çoklu okuma oylama/alfabe korumaları, eğim/sürh/PDF sayfa kontrolleri, sıkı yasal model eşlemesi, onaylı geri bildirim filtresi, mühür katalog sıralaması, PAGE-XML baseline doğruluğu ve takvim/arşiv/siyâkat kenar düzeltmeleri. Açık bilgi bankası v3.2.5 değişmedi; yeni CER/WER ölçümü yapılmadı.
> - **`v3.2.8`** — Denetim düzeltmeleri: özel arşive güvenli okuma kaydı, FTS arama, MCP hata durumları, tarih doğrulaması ve kurulum kaldırma güvenliği. Açık bilgi bankası v3.2.5 değişmedi.
> - **`v3.2.7`** — Gemini CLI kurulumu eklendi. Kurucu, güncellemeyi geçici dizinde sınar ve hata durumunda önceki kurulumu geri yüklemeyi dener. Kurulumunuzu `--doctor` ile denetleyebilirsiniz. Okuma karşılaştırması Osmanlıca harf ayrımlarını korur, sayı değişikliklerini ve atlanan kelimeleri işaretler.
> - **`v3.2.6`:** F7–F12 güvenlik/platform düzeltmeleri (SQLite `file:` URI kaçışı, PAGE-XML `DOCTYPE` ve IIIF `requiredStatement` koruması, `PALEO_TWIN_MAP` / Latin trigram fallback), CI önbellekleme (`macos-latest` timeout çözümü), saf MIT `LICENSE`, `CHANGELOG.md` ve `CITATION.cff` eklendi (`v3.2.5` açık bilgi bankası değişmeden kullanılır).
> - **`v3.2.5`:** `ibare_ara.py` için izole `latin_ibare_frekans` (`5.450`) yedeği ve genişletilmiş istatistiksel/olgusal bilgi bankası (`3.034.276` bigram, `2.024.804` trigram, `407.268` dönem frekansı, `55.170` unigram, `1.308` ricâl, `2.066` diplomatik kalıp; sıfır ham-metin sızıntısı).
> - Tüm sürüm geçmişi için bkz. [CHANGELOG.md](CHANGELOG.md) · [English](CHANGELOG.en.md).

> **Ek ücretli API gerekmez:** Kendi yapay zekâ uygulamanızın mevcut modelini kullanır. Tüm sözlük, rasm, yer adı, siyâkat, ebced ve takvim doğrulamaları **bilgisayarınızda tamamen çevrimdışı** çalışır.

---

## Kimler Kullanabilir?

Tarihçiler, arşiv araştırmacıları, ilahiyat/edebiyat öğrencileri, soy ağacı/tapu kaydı inceleyenler ve Osmanlıca belge okumak isteyen herkes.

---

## Tek Komutla Kurulum

### 1. Antigravity ile Kurulum
Antigravity sohbetine şu cümleyi yazmanız yeterlidir:
> `https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani adresindeki Osmanlıca Uzmanı becerisini kur ve çalıştığını doğrula.`

Yerel HTR (`Azra`) + Helsinki sinirsel dil modelleriyle birlikte kurmak isterseniz *(isteğe bağlı, önerilir)*:
> `https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani adresindeki Osmanlıca Uzmanı becerisini --with-htr (yerel HTR ve sinirsel dil modelleri) ile birlikte kur ve çalıştığını doğrula.`

> **Kurulumu Yapan Yapay Zekâ Ajanları (Antigravity / Codex / Claude Code) İçin Talimat:** Kullanıcı bu repoyu yalnızca *"kur"* diyerek paylaştıysa ve `--with-htr` tercihini açıkça belirtmediyse, `kurulum.py` komutunu çalıştırmadan önce kullanıcıya tek kısa bir soruyla sor: *"Standart hafif kurulumun yanında, zor el yazmalarında okuma ve doğrulama kalitesini artıran isteğe bağlı yerel HTR (`Azra-1-Mini-0.8b`) ve Helsinki sinirsel dil modellerini (`--with-htr`) de kurayım mı? (Python 3.10+, macOS'ta toplam ~5,75 GB / CUDA'da ~7,5–9 GB disk alanı gerekir; modeller ilk kullanımda tek tek iner; Helsinki modelleri ticari olmayan akademik kullanım / `CC BY-NC 4.0` içindir.)"* Kullanıcı **evet** derse `--with-htr` bayrağıyla, **hayır** derse standart komutla kurulumu tamamla.

veya terminalde doğrudan:
```bash
python3 kurulum.py --client antigravity

# İsteğe bağlı yerel HTR (Azra) + Helsinki sinirsel dil modeli ortamıyla (.venv_htr, Python 3.10+)
python3 kurulum.py --client antigravity --with-htr
# veya profil seçimiyle: --profile core | academic-nlp | local-htr
```
*(Modelleri ayrıca indirmeniz gerekmez; `--with-htr` ile `.venv_htr` kurulduktan sonra her model yalnızca ilgili araç ilk kez çağrıldığında Hugging Face üzerinden otomatik iner.)*

### 2. Codex, Claude Code ve Gemini CLI ile Kurulum
```bash
# Codex (~/.codex/skills + ~/.codex/config.toml)
python3 kurulum.py --client codex

# Claude Code (~/.claude/skills + ~/.claude.json)
python3 kurulum.py --client claude

# Gemini CLI (~/.gemini/skills + ~/.gemini/settings.json) — macOS / Linux / Windows
python3 kurulum.py --client gemini

# Tüm desteklenen istemcilere birlikte kurulum
python3 kurulum.py --client all

# İsteğe bağlı .venv_htr (Azra HTR + Helsinki sinirsel LM, Python 3.10+) tüm istemcilerde çalışır:
python3 kurulum.py --client codex --with-htr     # veya --client claude / antigravity / gemini / all

# Çevrimdışı yerel veritabanı dosyasıyla kurulum
python3 kurulum.py --db-source /yol/osmanlica_public_kb.db.gz
```
`kurulum.py` sistem Python'ına dokunmadan `~/.osmanlica-uzmani/.venv` içinde izole ortam kurar, görüntü/PDF bağımlılıklarını (`Pillow`, `NumPy`, `OpenCV`, `PyMuPDF`) yükler, GitHub Release üzerinden açık bilgi bankasını indirip **SHA-256** ve `PRAGMA quick_check` ile doğrular, mevcut diğer skill/MCP ayarlarınızı ve varsa özel kurulumlarınızı korur.

### 3. Masaüstü ChatGPT ile Kurulum
Yerel bilgisayar erişimi ve MCP desteği bulunan masaüstü ChatGPT sohbetine şunu yazın:
> `https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani deposunu masaüstü ChatGPT için standart kurulumla kur (--client chatgpt), kurulum testlerini çalıştır ve bilgi_bankasi_ara ile ferman sorgusunu doğrula.`

Depoyu indirdikten sonra terminalden de çalıştırabilirsiniz:
```bash
python3 kurulum.py --client chatgpt
```
Windows'ta `py -3 kurulum.py --client chatgpt` kullanın. Python 3.9+ gereklidir.
`chatgpt`, masaüstü uygulamasının Codex ile paylaştığı `~/.codex/config.toml` ve skill dizinini kullanır; ayrıca Codex CLI kurmak gerekmez. Kurulumdan sonra **Settings → MCP servers → Restart** ile sunucuyu yeniden başlatın ve yeni sohbet açın. Yerel erişim/MCP seçeneği olmayan bir sohbet bu kurulumu bilgisayarınızda çalıştıramaz.

Ayrıntılı kurulum, doğrulama ve web sürümünün ayrı bağlantı gereksinimleri: [docs/KURULUM_CHATGPT.md](docs/KURULUM_CHATGPT.md).

### 4. Gemini CLI ve Gemini masaüstü ile Kurulum
- **macOS / Linux / Raspberry Pi:** `python3 kurulum.py --client gemini`
- **Windows PowerShell:** `py -3 kurulum.py --client gemini`
- **Gemini for Mac:** Standart kurulumdan sonra Görev modunda Özelleştir → Bağlayıcılar → Özel → Yerel MCP ile elle bağlantı. Gerçek `rasm_ara` çağrısı Mac üzerinde doğrulandı; tam dosya erişimi kullanıcı onayı olmadan açılmaz.
- **Gemini for Windows:** Yerel MCP masaüstü desteği doğrulanmadı; Windows'ta Gemini CLI kullanın. Linux/Raspberry Pi için de CLI önerilir.

CLI ve masaüstü bağlantıları ayrıdır. Ayrıntılı adımlar, doğrulama ve güvenlik notları: [Gemini kurulum kılavuzu](docs/KURULUM_GEMINI.md) · [English](docs/INSTALL_GEMINI.en.md).

---

## Kullanıcı Kendi Yapay Zekâ Modelini Nasıl Kullanır?

Osmanlıca Uzmanı ayrı bir yapay zekâ API anahtarı istemez. Kendi kullandığınız yapay zekâ (Gemini, Claude, GPT/Codex vb.) görseli okur; bu paketteki `SKILL.md` okuma metodolojisini uygular ve **17 yerel MCP aracını** (`belge_hazirla`, `satir_bol`, `bolge_yakinlastir`, `metin_dogrula`, `rasm_ara`, `satir_rasm_coz`, `duzeltme_kaydet`, `gorsel_kelime_ara`, `satir_htr_oku`, `bilgi_bankasi_ara`, `yer_adi_ara`, `ibare_ara`, `olcu_sikke_fon_ara`, `siyakat_coz`, `ebced_hesapla`, `takvim_cevir`, `pagexml_iiif_islem`) çağırarak okumayı doğrular.

## İnternet Olmadan Hangi Özellikler Çalışır?

- **382.818** açık sözlük ve açık derlemde tanıklanmış kelime kaydı (**110.251** benzersiz Arap harfli yazılış, **69.185** doğrulanmış Latin transkripsiyon, **40.181** doğrudan sözlük anlamı + **29.892** çekim formu)
- **38.760** Osmanlıca ibare ve kalıp
- **150.067** tarihî Osmanlı yer adı
- **164.679** Osmanlıca bigram + **3.034.276** Latin bigram + **2.024.804** Latin trigram + **407.268** dönemsel kelime frekansı (`ppm`) + **55.170** izole Latin unigram frekansı + **5.450** izole Latin ibare frekansı *(doğrulanmış açık lisanslı derlemler ve açık yayınlardan türetilen ham metin içermeyen istatistiksel özetler)*
- **2.066** diplomatik kalıp, **101** siyâkat işareti, **347** resmî BOA fon kodu, **1.308** Osmanlı & yabancı ricâl/hükümdar kronolojisi, **75** morfoloji ek kuralı ve ölçü/sikke tabloları
- Tüm görsel iyileştirme (`WEBP`, `JPG`, `PNG`, `PDF`, sürh/kırmızı mürekkep ayrıştırma, `--oto-yon`), satır bölme/sayfalama, PAGE-XML/ALTO-XML/IIIF, güvenli çalışma alanı kısıtlaması, hat türüne duyarlı `v2.5.2` rasm (`belge_varliklari` önbellekli), N-yönlü konsensüs, morfoloji/kırık çoğul, diplomatik şablon, tarihsel tutarlılık, siyâkat *yekûn* sağlaması, ebced ve takvim araçları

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
   - **Hafif çekirdek kurulum:** PyTorch, Transformers, Kraken ve model ağırlıkları toplamda macOS'ta ~5,75 GB (`.venv_htr` ~850 MB + 4 model ~4,9 GB), Windows/Linux CUDA ortamında ~7,5–9 GB disk alanı gerektirebilir (modeller tek seferde değil, yalnızca ilgili araç ilk kez çağrıldığında iner); bu nedenle yalnızca izole `.venv_htr` (`requirements-htr.txt`) ortamında isteğe bağlı olarak kurulur.
   - **Görsel-kanıt önceliği:** Çekirdek okuma ve rasm doğrulaması haricî ML katmanı olmadan da sorunsuz çalışır; sinirsel modeller yalnızca ek doğrulama sinyali olarak kullanılır.
3. **Kraken Kullanım Alanları:** Kurulu olduğunda özellikle Rik'a, Divanî ve Ta'lîk el yazmaları, eğri/sıkışık satırlar, çok sütunlu veya silik belgelerde gelişmiş satır bölütleme ve poligon maskeleme seçeneği sunar. OpenCV ve Kraken çıktıları gerektiğinde karşılaştırılarak doğrulanır.
4. **Yerel HTR ve Gizlilik Notu:** `--with-htr` (`requirements-htr.txt`) ile `OttomanNLP/Azra-1-Mini-0.8b` ve Helsinki sinirsel dil modelleri otomatik olarak hazır hale gelir (modeller ilk çağrıda iner). **`kraken` paketi `requirements-htr.txt` içine dâhil değildir**; Kraken kullanmak için `.venv_kraken_yolo` içinde ayrıca `pip install kraken` çalıştırmanız ve Kraken HTR okuması (`satir_htr_oku`) için kendi `.mlmodel` dosyanızı `OSMANLICA_KRAKEN_MODEL` ile tanımlamanız gerekir (açıkça seçilen eksik motor hata verir). Yerel `feedback.db` ve `crops/` kesitleri yalnızca bilgisayarınızda tutulur (`uzman_onayi` varsayılan olarak `false`'tur); hassas arşiv görselleri `delete_correction()` / `purge_unapproved()` ile temizlenebilir.
5. **Hedef Mimari (Gelişmiş Akademik Okuma Modu):**
   ```text
   OpenCV + Kraken + Osmanlıca HTR modeli + kullanıcının GPT/Gemini/Claude modeli + sözlük, rasm ve isteğe bağlı sinirsel doğrulama
   ```

---

## Güncelleme, Kaldırma ve Sorun Giderme

Güncelleme, tanılama ve kaldırma için kurulumda seçtiğiniz istemciyi belirtin. Örneklerdeki Codex yerine gerekirse gemini, claude veya antigravity yazın. Windows’ta python3 yerine py -3 kullanın. Salt okunur tanılama dosya yollarını ve veritabanı özetini denetler. Modelleri çalıştırmaz.

`python3 kurulum.py --client codex --doctor`


- **Güncelleme:** `python3 kurulum.py --client codex --update`
- **Mevcut kuruluma sonradan HTR + sinirsel dil modeli ekleme:** `python3 kurulum.py --client codex --update --with-htr` *(Python 3.10+ gerektirir; mevcut veritabanı ve ayarlarınız korunur)*
- **Kaldırma:** `python3 kurulum.py --client codex --uninstall` *(diğer skill ve MCP ayarlarınız korunur)*
- **Sorun Giderme:**
  - *Python sürüm hatası:* Python 3.9 veya üzeri gerekir (`python3 --version`).
  - *Görüntü işleme paketleri:* `kurulum.py` varsayılan olarak Pillow, NumPy, OpenCV ve PyMuPDF bağımlılıklarını yalnızca izole `.venv` içine kurar; gerekirse `--skip-pip` ile atlanabilir.
  - *Kurulum yarıda kalırsa:* `kurulum.py` önceki geçerli kurulumu ve MCP yapılandırmasını otomatik olarak geri yükler (rollback).

## Lisans, Atıf ve Açık Veri Bildirimleri

- **Yazılım Kodu:** [LICENSE](LICENSE) (MIT Lisansı).
- **Sürüm Notları:** [CHANGELOG.md](CHANGELOG.md) · [English](CHANGELOG.en.md).
- **Akademik Atıf:** [CITATION.cff](CITATION.cff).
- **Açık Bilgi Bankası (`osmanlica_public_kb.db.gz`):** Ayrı veri lisanslarına tabidir (CC BY-SA 4.0, Apache-2.0, MIT ve tarihî yer adları / HisTR için **CC BY-NC 4.0 — Ticari Olmayan Kullanım**). Ayrıntılar ve atıf bildirimleri için [LICENSE_NOTICES.md](LICENSE_NOTICES.md) dosyasına bakın.

Yalıtılmış satır bölütleme için `OSMANLICA_KRAKEN_YOLO_PYTHON` değişkenini Kraken veya Ultralytics kurulu ortamdaki Python çalıştırılabilir dosyasının tam yoluna ayarlayın. `OSMANLICA_YOLO_LINE_MODEL` yerel YOLO ağırlık dosyasını göstermelidir.

### Özel arşive okuma ekleme

Açık bilgi bankası salt okunurdur. Mevcut özel arşiv veritabanınıza okuma eklemek için `python osmanlica_sorgula.py --arsiv-db /yol/ozel_arsiv.db --okuma-ekle okuma.json` kullanın. `--okumalar` ile aynı arşivi sorgulamak için de `--arsiv-db` belirtin. Arşiv dosyası önceden mevcut olmalı ve `dogrulanmis_okumalar` tablosunu içermelidir.

Siyâkat görsel ve örnek veri dosyaları bu pakete dahil değildir; bu nedenle `siyakat.py test` örnek verisi bulunmadığını bildirir.

Takvim aracında Hicrî ve Rûmî 200–399 arası üç haneli yıllar Osmanlı arşiv geleneği varsayılarak 1000 eklenerek yorumlanır. Tarihî bağlamı ayrıca kontrol edin; kesin günü belirtilmeyen veya yaklaşık tarih ifadeleri kesin güne çevrilmez.
