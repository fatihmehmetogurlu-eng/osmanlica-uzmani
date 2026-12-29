# Osmanlıca Uzmanı (v3.2.5)

**Osmanlıca Uzmanı**, kendi yapay zekâ modelinizle (Antigravity, Codex, Claude Code veya MCP destekli diğer istemcilerle) Osmanlı Türkçesi arşiv belgelerini, matbu metinleri ve el yazmalarını yüksek disiplinle okumanızı, transkribe etmenizi ve tarihsel olarak doğrulamanızı sağlayan açık kaynaklı bir uzmanlık becerisi ve yerel araç setidir.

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

> **v3.2.5 yenilikleri:**
> - **İzole istatistiksel ibare yedeği (`ibare_ara.py`):** Ana `osmanlica_ibareler` tablosunda bulunmayan resmî/arşiv kalıpları için `latin_ibare_frekans` (`5.450` kayıt) ikincil (fallback) sorgusu eklendi (`post_ocr_dogrula.py` içindeki `latin_unigram_frekans` ile paralel).
> - **Genişletilmiş açık istatistiksel ve olgusal bilgi bankası (`osmanlica_public_kb.db`):** `latin_bigram` **`3.034.276`** (`+1.046.023`), `latin_trigram` **`2.024.804`** (`+238.558`), `donem_kelime_frekans` **`407.268`** (`+33.426`), izole `latin_unigram_frekans` **`55.170`** (`+26.278`), izole `latin_ibare_frekans` **`5.450`**, `rical_kronoloji` **`1.308`**, `elkab_resmiyye` **`44`**, `diplomatik_kaliplar` **`2.066`**, `siyakat_tahrir_sozlugu` **`46`**, `olcu_sikke_birimleri` **`36`**. Tüm ham-metin tabloları `0`, sızıntı taraması `leak_count=0`.
>
> **v3.2.4 yenilikleri:**
> - **Genişletilmiş açık istatistiksel bilgi bankası (`osmanlica_public_kb.db`):** `latin_bigram` **`1.988.253`**, `latin_trigram` **`1.786.246`**, yüzyıl-normalize `donem_kelime_frekans` **`373.842`** (14.–20. yy tutarlı PPM), izole `latin_unigram_frekans` **`28.892`**, `yer_adlari` **`150.067`** (`+1.214`) ve **`347`** resmî BOA fon kodu (`+39`). Ham metin tabloları `0` tutulmuştur.
> - **BOA fon, rasm ve diyakritik düzeltmeleri:** `olcu_sikke_fon.py`, `rasm_scoring_v252.py`, `rasm_ara.py` ve `post_ocr_dogrula.py` içinde `.d`/`.e` & Türkçe/ASCII büyük-küçük harf katlama, 2 harfli fon kodlarında dosya uzantısı (`.md`) koruması, NFC/makron normalizasyonu, `kelime_trigram` köprüsü ve `latin_unigram_frekans` doğrulama yedeği eklendi.
>
> **v3.2.3 düzeltmeleri:**
> - **Uyarlanabilir tekrar döngüsü (anti-loop) koruması (`htr_engine.py`):** Yoğun *Dîvânî* ve *Siyâkat* satırlarında `Azra-1-Mini-0.8b`'nin tekrar döngüsüne girmesini yakalayıp otomatik olarak `repetition_penalty=1.25` + `no_repeat_ngram_size=4` ile yeniden deneyen ve gerekirse kuyruk tekrarı budayan 2 aşamalı koruma eklendi (`loop_detected`, `loop_recovered`).
> - **README şeffaflığı ve sıralaması:** Antigravity en-iyi-sonuç rehberi ve *"Okuma Doğruluğu Nasıl Belirlenir?"* notu sürüm yeniliklerinin önüne taşındı.
>
> **v3.2.2 düzeltmeleri:**
> - **Güvenlik ve otomatik DB keşfi:** `osmanlica_mcp_server.py` içindeki sabit yerel yol temizlendi, `OSMANLICA_HOME` ve `osmanlica_public_kb.db` otomatik keşfi eklendi (docstring 17 araca güncellendi); `satir_bol.py` (YOLO poligon maske), `htr_engine.py` (`_clean_churro_text`), `muhur_eslestir.py` (TÜYEK `dinov3_vit`) ve `neural_lm.py` (`_detect_peft_adapter`) eşitlendi; `rasm_ara.py` çift tanımlı yardımcı blok temizlendi.
>
> **v3.2.1 düzeltmeleri:**
> - **Kaba yönelim (`--oto-yon`) düzeltmesi:** `belge_hazirla.py` içindeki `detect_coarse_orientation()` kenar/çerçeve çizgisi hassasiyeti düzeltildi (50 gerçek arşiv belgesinde yanlış `90°` dönüş oranı **`%62 → %8`**, *Rik'a*'da **`0/18`**).
> - **2 katmanlı Osmanlıca ek soyma & ünsüz yumuşaması:** `post_ocr_dogrula.py` içinde zincirleme ek soyma ve `ğ→k`, `b→p`, `c→ç`, `d→t` kök geri kazanımı eklendi (gerçek arşiv metinlerinde daha yüksek sözlük kapsaması ve daha düşük gecikme).
>
> **v3.2.0 yenilikleri:**
> - **Kapsamlı Osmanlı & Yabancı Prosopografi (`rical_kronoloji` — 1.175 kayıt, Wikidata CC0 1.0 + olgusal kronoloji):** 530 Osmanlı devlet adamı (36 padişah Osmanlıca imlâ & doğum/ölüm bilgileriyle), 424 yabancı hükümdar (Bizans, Habsburg/Avusturya, Rusya, Fransa, İngiltere/Birleşik Krallık, Venedik, Papalık, İspanya, Prusya/Almanya, İsveç, Polonya, Macaristan, İran, Memlûk vb.), 164 yabancı diplomat/devlet adamı (Bâb-ı Âlî sefîrleri) ve 57 tâbi/eyalet yöneticisi. Osmanlıca arşiv lakap ve imlâlarıyla (`Şarlken`, `Deli Petro`, `Demirbaş Şarl`, `I. Fransuva`, `Şah İsmâil`, `Stratford Canning`, `Napolyon Bonapart`).
> - **Hızlı ters-indeksli & diyakritik-katlamalı eşleyici:** `post_ocr_dogrula.py` içinde `_match_rical_in_text()` ile `< 50 ms` doğrulama ve genel kelimelerde (`kanuni`, `fatih`, `Büyük Elçi`, `Ali`, `Mehmed`, `Sultan`) yanlış pozitif koruması.
> - **308 resmî BOA fon kodu & 2.054 diplomatik kalıp:** `boa_fon_kodlari` `159 → 308`, `diplomatik_kaliplar` `2.036 → 2.054` (tamamen olgusal).
> - **Yeni arama desteği:** `bilgi_bankasi_ara(tablo="rical")` (isim/alias veya Hicrî/Milâdî yıl) ve CLI'da `python3 osmanlica_sorgula.py -r "Petro" --devlet Rusya` / `-r "1536"`.
>
> **v3.1.1 yenilikleri:**
> - **17 yerel MCP aracı:** Yeni **`pagexml_iiif_islem`** ile **PAGE-XML (2013/2019)**, **ALTO-XML v4** dışa/içe aktarım ve SSRF korumalı **IIIF v2/v3** manifest çözümleme.
> - **Genişletilmiş olgusal bilgi bankası:** **212** ricâl/padişah kronolojisi (36 Osmanlı padişahının tamamı + sadrazam/şeyhülislâm/kaptan-ı deryâ/nâzır), **159** BOA fon kodu (`olcu_sikke_fon.py` çevrimdışı 160 fon), **75** morfoloji eki ve **Arapça kırık çoğullar** (*mükesser cem'*).
> - **Yeni doğruluk ve görsel ön-işleme katmanları:** HSV+LAB **sürh (kırmızı mürekkep)** ayrıştırma, `--oto-yon` 0°/90° yönelim düzeltme, **belge-içi varlık önbelleği** (`belge_varliklari`, `<= 3.5`), **N-yönlü çoklu model konsensüsü** (`align_multi_readings`), **diplomatik yapı kontrolü** (10 belge türü), **Siyâkat *yekûn* sağlaması** ve dönmeye dayanıklı radyal/polar mühür parmak izi.
> - **İsteğe bağlı yeni yerel AI kancaları & profiller:** `stanford-oval/churro-3B` (`churro` backend), `enesyila/Ota-Translit-Qwen3.5-4B` (`--task translit`), `enesyila/ottoman-seal-embeddings` / `dinov2`, YOLO satır bölütleme ve `kurulum.py --profile core|academic-nlp|local-htr`.
> - **v3.0.0:** İsteğe bağlı Helsinki Üniversitesi sinirsel Osmanlıca dil modeli katmanı (`ota-roberta-base`, `ota-roberta-base-kadisicilleri`, `ota-mdeberta-v3-base-ner`) — `metin_dogrula` içinde `sinirsel_ner` ve `sinirsel_sirala` (`MAX_NEURAL_LM_BONUS=6.0`, ticari olmayan akademik kullanım).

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

Osmanlıca Uzmanı ayrı bir yapay zekâ API anahtarı istemez. Kendi kullandığınız yapay zekâ (Gemini, Claude, GPT/Codex vb.) görseli okur; bu paketteki `SKILL.md` okuma metodolojisini uygular ve **17 yerel MCP aracını** (`belge_hazirla`, `satir_bol`, `bolge_yakinlastir`, `metin_dogrula`, `rasm_ara`, `satir_rasm_coz`, `duzeltme_kaydet`, `gorsel_kelime_ara`, `satir_htr_oku`, `bilgi_bankasi_ara`, `yer_adi_ara`, `ibare_ara`, `olcu_sikke_fon_ara`, `siyakat_coz`, `ebced_hesapla`, `takvim_cevir`, `pagexml_iiif_islem`) çağırarak okumayı doğrular.

## İnternet Olmadan Hangi Özellikler Çalışır?

- **382.818** açık sözlük ve açık derlemde tanıklanmış kelime kaydı (**110.251** benzersiz Arap harfli yazılış, **69.185** doğrulanmış Latin transkripsiyon, **40.181** doğrudan sözlük anlamı + **29.892** çekim formu)
- **38.760** Osmanlıca ibare ve kalıp
- **150.067** tarihî Osmanlı yer adı
- **164.679** Osmanlıca bigram + **1.988.253** Latin bigram + **1.786.246** Latin trigram + **373.842** dönemsel kelime frekansı (`ppm`) + **28.892** izole Latin unigram frekansı *(doğrulanmış açık lisanslı derlemler ve açık yayınlardan türetilen ham metin içermeyen istatistiksel özetler)*
- **2.054** diplomatik kalıp, **101** siyâkat işareti, **347** resmî BOA fon kodu, **1.175** Osmanlı & yabancı ricâl/hükümdar kronolojisi, **75** morfoloji ek kuralı ve ölçü/sikke tabloları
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
4. **Yerel HTR ve Gizlilik Notu:** `--with-htr` (`requirements-htr.txt`) ile `OttomanNLP/Azra-1-Mini-0.8b` ve Helsinki sinirsel dil modelleri otomatik olarak hazır hale gelir (modeller ilk çağrıda iner). **`kraken` paketi `requirements-htr.txt` içine dâhil değildir**; Kraken kullanmak için `.venv_htr` içinde ayrıca `pip install kraken` çalıştırmanız ve Kraken HTR okuması (`satir_htr_oku`) için kendi `.mlmodel` dosyanızı `OSMANLICA_KRAKEN_MODEL` ile tanımlamanız gerekir (kurulu değilse `satir_bol` sessizce OpenCV ile devam eder). Yerel `feedback.db` ve `crops/` kesitleri yalnızca bilgisayarınızda tutulur (`uzman_onayi` varsayılan olarak `false`'tur); hassas arşiv görselleri `delete_correction()` / `purge_unapproved()` ile temizlenebilir.
5. **Hedef Mimari (Gelişmiş Akademik Okuma Modu):**
   ```text
   OpenCV + Kraken + Osmanlıca HTR modeli + kullanıcının GPT/Gemini/Claude modeli + sözlük, rasm ve isteğe bağlı sinirsel doğrulama
   ```

---

## Güncelleme, Kaldırma ve Sorun Giderme

- **Güncelleme:** `python3 kurulum.py --update`
- **Mevcut kuruluma sonradan HTR + sinirsel dil modeli ekleme:** `python3 kurulum.py --update --with-htr` *(Python 3.10+ gerektirir; mevcut veritabanı ve ayarlarınız korunur)*
- **Kaldırma:** `python3 kurulum.py --uninstall` *(diğer skill ve MCP ayarlarınız korunur)*
- **Sorun Giderme:**
  - *Python sürüm hatası:* Python 3.9 veya üzeri gerekir (`python3 --version`).
  - *Görüntü işleme paketleri:* `kurulum.py` varsayılan olarak Pillow, NumPy, OpenCV ve PyMuPDF bağımlılıklarını yalnızca izole `.venv` içine kurar; gerekirse `--skip-pip` ile atlanabilir.
  - *Kurulum yarıda kalırsa:* `kurulum.py` önceki geçerli kurulumu ve MCP yapılandırmasını otomatik olarak geri yükler (rollback).

## Lisans ve Açık Veri Bildirimleri

- **Yazılım Kodu:** [LICENSE](LICENSE) (MIT Lisansı).
- **Açık Bilgi Bankası (`osmanlica_public_kb.db.gz`):** Ayrı veri lisanslarına tabidir (CC BY-SA 4.0, Apache-2.0, MIT ve tarihî yer adları / HisTR için **CC BY-NC 4.0 — Ticari Olmayan Kullanım**). Ayrıntılar ve atıf bildirimleri için [LICENSE_NOTICES.md](LICENSE_NOTICES.md) dosyasına bakın.
