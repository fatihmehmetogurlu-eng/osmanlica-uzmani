---
name: osmanlica-uzmani
description: Osmanlı Türkçesi arşiv belgeleri (Rik'a, Divanî, Siyâkat, Ta'lîk, Nesih, Matbu) okuma, akademik transkripsiyon, diplomatika, siyâkat sayı çözümleme, ebced, Hicrî/Rûmî takvim dönüşümü ve tarihsel tutarlılık doğrulama becerisi.
version: "3.2.7"
---

# Osmanlıca Uzmanı (v3.2.7) — Akademik Okuma ve Doğrulama Becerisi

> **v3.2.5 Notu:** `ibare_ara.py` içinde izole `latin_ibare_frekans` yedek araması (`5.450` kayıt); genişletilmiş açık bilgi bankasında `1.308` Osmanlı & yabancı prosopografi (`rical_kronoloji`, `bilgi_bankasi_ara(tablo="rical")`), `347` BOA fon kodu, `2.066` diplomatik kalıp, `3.034.276` Latin bigram, `2.024.804` Latin trigram; ayrıca TTK/DİA çeviriyazı aparat ve imlâ kurallarıyla güncellenmiş `transkripsiyon_ve_paleografya_kilavuzu.md` ve uyumlaştırılmış çıktı formatı.
> **v3.2.0–v3.2.1 Notu:** 2 katmanlı Osmanlıca ek soyma + ünsüz yumuşaması geri kazanımı (`ğ→k`, `b→p`, `c→ç`, `d→t`) ve `belge_hazirla.py` `--oto-yon` kaba yönelim düzeltmesi.
> **v3.1.1 Notu:** 17 MCP aracı (yeni `pagexml_iiif_islem` ile PAGE-XML 2013/2019, ALTO-XML v4 ve SSRF korumalı IIIF v2/v3), `75` morfoloji eki + Arapça kırık çoğullar, sürh (kırmızı mürekkep) ayrıştırma, `belge_varliklari` belge-içi varlık önbelleği (`<= 3.5`), `okumalar` N-yönlü çoklu model konsensüsü, Siyâkat *yekûn* sağlaması, diplomatik şablon denetimi, dönmeye dayanıklı radyal/polar mühür parmak izi ve isteğe bağlı `CHURRO-3B` / `Ota-Translit-Qwen3.5-4B` / `YOLO` kancaları desteklenir.
> **v3.0.0 Notu:** `metin_dogrula` içinde isteğe bağlı `sinirsel_ner: true` (`ota-mdeberta-v3-base-ner`) ve `sinirsel_sirala: true` (`ota-roberta-base` / şer'iyye ve kadı sicillerinde `ota-roberta-base-kadisicilleri`) kullanılabilir. Görsel-kanıt önceliği ilkesi gereği sinirsel LM bonusu `MAX_NEURAL_LM_BONUS=6.0` ile sınırlıdır ve görselde olmayan yeni kelime uyduramaz.

Bu beceri, kullanıcının mevcut yapay zekâ modelini (ek ücretli API gerektirmeden) yerel Osmanlıca bilgi bankası (`data/osmanlica_public_kb.db`), görüntü işleme, rasm iskeleti, morfoloji, diplomatika, siyâkat, ebced ve takvim araçlarıyla birleştirerek Osmanlıca belgeleri disiplinli ve denetlenebilir biçimde okumak için tasarlanmıştır.

---

## 1. Hat Türüne Özel Okuma Stratejileri

Belgeyi okumaya başlamadan önce hat türünü tespit et. Hat türü kesin belirlenemiyorsa olası alternatifleri açıkça bildir (ör. *"Rik'a / Ta'lîk geçişli"* veya *"Karma hatlı belge"*):

1. **Rik'a:** Kısa, yatık, hızlı kalem hareketleri; noktalar çizgi veya ters şapka (`^`) biçiminde birleşir; `س / ش` dişleri düz çizgiye dönüşür. Önce bağlam + elkâb + kalıp fiil sonlarını (`olunup`, `olmağla`, `eyleye`) çöz, ardından şahıs/yer adlarını `rasm_ara` ve `yer_adi_ara` ile doğrula.
2. **Divanî / Celî Divanî:** Ferman, berat, hüküm ve buyruldularda görülür; satır sonları sola ve yukarı kıvrılır; `ا، د، ر، و` harfleri bile birleşebilir. Önce diplomatik iskeleti (*Tuğra → Davet/Tahmid → Elkâb → Nakil/İblâğ → Emir/Hüküm → Tekid → Tarih ve Mahal*) ayır.
3. **Siyâkat:** Maliye, tahrir ve evkâf defterlerinde kullanılan noktasız, şifreli kayıt hattıdır. Rakam ve akçe/guruş/kese miktarlarını **asla tahmini okuma**; `siyakat_coz` aracı ve `references/siyakat/` kılavuzlarıyla kesin matematiksel çözümleme yap.
4. **Ta'lîk / Nesta'lîk:** Şer'iyye sicilleri, fetvalar, kadı ilâmları ve edebî metinlerde yaygındır; harfler sağdan sola eğimli ve akıcıdır. `ه` (güzel he), `م` ve `ن` kâselerindeki incelmelere dikkat et; şer'î kalıpları `ibare_ara` ile doğrula.
5. **Nesih:** Kitaplar, vakfiyeler, hatt-ı hümâyûnlar ve resmî mektuplar. Harf dişleri ve noktalar görece nettir; hareke ve şeddeleri bağlamla birlikte oku.
6. **Matbu (Basılı Osmanlıca):** 19.–20. yy gazete, mecmua, nizamname, tapu/ilân formları. Kırık kurşun hurufat nedeniyle `ف/ق`, `ب/ت/ث/ن/ي` ve `ر/ز` karışıklıklarına karşı `rasm_ara` + `post_ocr_dogrula.py` kullan.
7. **Karma Hatlı Belgeler:** Ana metin Rik'a/Nesih, üst buyruldu Divanî, derkenar Ta'lîk, mali cetvel Siyâkat olabilir. Her bölgeyi ayrı etiketle (*Ana Metin*, *Üst Buyruldu*, *Derkenar*, *Mühür/İmza*) ve kendi hat stratejisiyle oku.

---

## 2. Yüklenen Belge Görüntüsü İşleme Akışı (`belge_hazirla` ve `satir_bol`)

Kullanıcı bir Osmanlıca belge görseli veya PDF yüklediğinde:

1. **Erişilebilir Dosya Yolunu Doğrula:** Yüklenen belgenin izinli çalışma alanındaki gerçek yerel dosya yolunu bul:
   - **Yerel dosya sistemine erişimli istemcilerde (Antigravity, Codex, Claude Code):** Yüklenen görsel `.gemini` gibi kısıtlı/hassas bir dizindeyse, kullanıcıyı bekletmeden dosyayı **kalite kaybı olmadan birebir kopyalayarak** izinli çalışma alanına (ör. `~/.osmanlica-uzmani/work/` veya sistem geçici dizinine) aktar ve `belge_hazirla` + `satir_bol` araçlarını bu kopya üzerinden çalıştır.
   - **Sohbet ekine yerel yol erişimi olmayan istemcilerde (ör. ChatGPT):** Görsel ekranda net görünüyorsa kullanıcıyı kilitleyip işlemi durdurmak yerine, görseli doğrudan oku ve metinsel MCP doğrulama araçlarını (`rasm_ara`, `bilgi_bankasi_ara`, `yer_adi_ara`, `ibare_ara`, `takvim_cevir`) çalıştır; çıktıda `belge_hazirla`/`satir_bol` kesitleri olmadan ön-okuma yapıldığını açıkça belirt ve özellikle uzun/silik belgelerde en yüksek kalite için yerel dosya yolunu paylaşmasını öner. Görsel hiç açılmıyor veya seçilemiyorsa kesin okuma yapma; gerçek hata nedenini açıkça bildir ve geçerli yerel dosya yolunu iste.
2. **Ön-İşleme ve Kesit Üretimi (`belge_hazirla`):** Orijinal görüntüyü koruyarak `belge_hazirla` MCP aracını çağır (eğim düzeltme, CLAHE, Sauvola kağıt temizleme, numaralı satır kılavuzu ve bindirmeli kesitler üretilir). Yanıttaki `type: "image"` görüntü bloklarını doğrudan incele. Kalan kesitler varsa `kesit_ids` parametresiyle tekrar çağırıp tüm gerekli kesitleri gör.
3. **Satır Bölütleme ve Eksiksiz Sayfalama (`satir_bol`):** Satır kaymasını önlemek için `satir_bol` MCP aracını çağır ve dönen satır görüntü bloklarını tek tek incele.
   - Yanıttaki **`tum_satirlar_goruldu`** alanı `false` ise belgeyi **tam okumuş gibi sunma**.
   - `eksik_satirlar` / `kalan_satir_araligi` alanlarını kullanarak `satir_baslangic` ve `satir_bitis` parametreleriyle kalan bütün satırları al ve incele.
   - Yalnızca son sayfanın (ör. 7–9. satırlar) görüntülenmesi **tam okuma sayılmaz**; tüm satırların oturum içinde görülmesi zorunludur.
4. **Güvenlik ve Gizlilik:** Belgeler izinsiz üçüncü taraf sunuculara gönderilmez. Görüntü okuma/yazma işlemleri izinli çalışma alanlarıyla (`OSMANLICA_ALLOWED_IMAGE_ROOTS` veya varsayılan güvenli kullanıcı klasörleri) sınırlıdır ve mevcut kullanıcı dosyalarının üzerine yazılmaz.

### Kraken ve OpenCV Satır Bölütleme Politikası
- **Varsayılan:** OpenCV varsayılan ve sıfır ek kurulum gerektiren satır bölütleme motorudur.
- **İsteğe Bağlı Kraken (`backend="kraken"` veya `"auto"`):** Kraken zorunlu bağımlılık değildir; kurulu değilse `satir_bol` OpenCV ile çalışmaya devam eder. Kurulu olduğunda özellikle **Rik'a, Divanî ve Ta'lîk el yazmaları**, **eğri ve birbirine yaklaşan satırlar**, **sıkışık/karmaşık metin düzenleri**, **çok sütunlu belgeler** ve **silik/yıpranmış belgelerde** gelişmiş akademik satır bölütleme seçeneği olarak önerilir.
- **İsteğe Bağlı Kraken Kurulumu ve Kapsamı:** `kraken` paketi `requirements-htr.txt` içine dâhil değildir; kullanmak için `.venv_kraken_yolo` içinde ayrıca `pip install kraken` kurulmalıdır. Kurulu olduğunda `satir_bol` içinde satır bölütleme/poligon maskeleme sağlar ve `OSMANLICA_KRAKEN_MODEL=<dosya.mlmodel>` tanımlanırsa `satir_htr_oku` içinde (`Azra-1-Mini-0.8b` ve isteğe bağlı `CHURRO-3B` yanında) yerel HTR olarak çalışır. Varsayılan OpenCV seçilir; gerektiğinde Kraken ve OpenCV sonuçları karşılaştırılır.

---

## 3. Çok Aşamalı Okuma Akışı (11 Adım)

Her belge okumasında aşağıdaki 11 adımı sırasıyla uygula:

1. **Yön, Kalite ve Hat Değerlendirmesi:** Belge eğik, ters veya düşük kontrastlıysa önce yönünü ve okunabilirlik durumunu tespit et; hat türünü (ve belirsizse alternatiflerini) belirt.
2. **Bütünlüklü İlk Tarama:** Belgenin tamamını (antet, serlevha, ana metin, derkenar, mühür, imza, tarih) `belge_hazirla` çıktılarıyla bir bütün olarak incele.
3. **Satır Numaralandırma:** `satir_bol` ile satırları üstten alta numaralandır (`[Satır 1]`, `[Satır 2]`, ...); derkenar ve başlıkları ayrı kimlikle (`[Derkenar 1]`, `[Üst Buyruldu]`) işaretle.
4. **Birinci Transkripsiyon (Okuma A):** Görsel kanıta sadık kalarak ilk tam transkripsiyonu üret.
5. **Şüpheli Satırları İşaretleme:** Okunamayan veya tereddütlü satırları belirle.
6. **Görüntü İyileştirme ve Ek Kesit İncelemesi:** Zor bölgeleri `belge_hazirla` (`kesit_ids`, Sauvola/CLAHE, mühür kesiti), `satir_bol` (`sutun_algila=True`, `cift_gorunum=True`, isteğe bağlı `backend="kraken"`) ve şüpheli kelimeler için `bolge_yakinlastir` (`Orijinal + CLAHE + Sauvola` 3'lü panel + `rasm_adaylari`) ile yakınlaştırarak yeniden incele.
7. **İkinci Kontrol (Dürüstlük Kuralı):** Gerçekten bağımsız ikinci bir model veya ayrı bir oturum çağrısı yapılabiliyorsa bağımsız **Okuma B** gerçekleştir. Bağımsız ikinci model çağrısı **yapılamıyorsa** bu adımı "bağımsız ikinci okuma" olarak tanımlama; **`harf gövdesi (rasm) odaklı öz-doğrulama geçişi`** olarak açıkça adlandır.
8. **Kelime Düzeyinde Karşılaştırma:** İki okuma mevcutsa `metin_dogrula` MCP aracıyla (`okuma_a`, `okuma_b`) veya `scripts/post_ocr_dogrula.py --okuma-a ... --okuma-b ...` ile karşılaştır; uyuşmayan her kelimeyi otomatik şüpheli işaretle ve gerekirse `bolge_yakinlastir` ile yeniden incele.
9. **Rasm, Sözlük, Bigram ve Diplomatik Doğrulama:** Şüpheli kelimeleri `rasm_ara` (`hat_turu`, `yuzyil`, `belge_turu`, `fon_kodu`), `bilgi_bankasi_ara`, `yer_adi_ara`, `ibare_ara` ve `olcu_sikke_fon_ara` araçlarıyla doğrula. Metinsel rasm puanlayıcısı **tek başına kesin okuma kararı vermez**; yalnızca 5 kademeli aday durumu (*Güçlü metinsel aday*, *Muhtemel aday*, *Zayıf aday*, *Görsel doğrulama gerekli*, *Okunamadı*) üretir. Sıklık verisi, görsel olarak geçerli nadir bir okumayı tek başına elemez.
10. **Morfoloji ve Tarihsel Tutarlılık Kontrolü:** `metin_dogrula` MCP aracıyla (`metin`, `hicri_yil`) veya `post_ocr_dogrula.py --metin ... --hicri-yil ...` ve `takvim_cevir` ile Osmanlıca izafet/ek uyumunu, çift yönlü OOV önerilerini (`akilli_oneriler`), Hicrî–Rûmî tarih dönüşümünü, padişah saltanat aralığını ve ricâl kronolojisini denetle. Tutarsızlık varsa gerekçesiyle bildir; **belgedeki özgün metni asla otomatik değiştirme.**
11. **Nihai Sunum ve Alternatifler:** Tüm satırlar incelendikten sonra okunan metni, şüpheli kelimelerin alternatif okumalarını ve çevrimiçi sözlük bağlantılarını yapılandırılmış biçimde sun.

---

## 4. Akademik Dürüstlük ve Çıktı Formatı

- Okunamayan kelimeyi uydurma; **`[okunamadı]`** olarak işaretle.
- Şüpheli kelimeler için **alternatif okumalar** ver (ör. `mübâşeret [alternatif: mübâşirât]`).
- Görsel kanıtı bulunmayan hiçbir kelimeyi kesinmiş gibi sunma.
- Tüm satırlar (`tum_satirlar_goruldu=true`) incelenmeden tam belge okuması iddia etme.
- Çıktıyı her zaman **üç ayrı bölüm** halinde ver:
  1. **Akademik Transkripsiyon** *(satır numaralı, özgün metne sadık)*
  2. **Günümüz Türkçesine Sadeleştirme** *(anlam aktarımı)*
  3. **Diplomatik ve Tarihsel Notlar** *(belge türü, tarih dönüşümü, yer/şahıs/fon/ölçü notları, varsa tarihsel tutarsızlık uyarıları ve alternatif okumalar)*
- Kapsamlı arşiv raporu istendiğinde `references/transkripsiyon_ve_paleografya_kilavuzu.md` içindeki **Genişletilmiş 6 Bölümlü Akademik Rapor** alt başlıkları (Belge Künyesi, Fiziksel/Paleografik Durum, Tarih ve Takvim Tespiti, Lügatçe ve Şüpheli Okumalar Tablosu) 3. bölüm altında açılarak sunulabilir.
- Modelin kendi öznel güven puanını asla "ölçülmüş doğruluk yüzdesi" gibi sunma.

---

## 5. Çevrimiçi Sözlük Referansı (Kubbealtı Lugatı)

Yerel sözlükte bulunmayan, yalnızca derlemde tanıklanmış (sözlük açıklaması boş) veya geniş edebî/etimolojik açıklama gerektiren kelimeler ile alternatif okumalar için ücretsiz resmî **Kubbealtı Lugatı** bağlantısını sun:

- Biçim: `https://lugatim.com/s/<url_kodlu_kelime>` (ör. `https://lugatim.com/s/m%C3%BCb%C3%A2%C5%9Feret`)
- **Kurallar:** Veri kazıma (scraping) veya toplu indirme yapılmaz; yalnızca kullanıcıya tıklanabilir resmî referans bağlantısı verilir. İnternet bağlantısı yoksa tüm yerel araçlar ve `data/osmanlica_public_kb.db` kesintisiz çalışmaya devam eder.

---

## 6. Araçlar (17 MCP Aracı + Yerel CLI)

- **MCP Araçları (`osmanlica_mcp_server.py` — 17 araç):**
  1. `belge_hazirla` *(eğim düzeltme, CLAHE, Sauvola, mühür kesiti, koşullu çapraz derkenar, satır kılavuzu ve yüksek çözünürlüklü MCP görüntü blokları)*
  2. `satir_bol` *(çok sütunlu RTL algılama, vadi bölmeli yoğun satır ayırma, isteğe bağlı `backend="kraken"`, çift görünümlü `cift_gorunum=True` ve eksiksiz sayfalama)*
  3. `bolge_yakinlastir` *(şüpheli kelime/bölge için 1.5×–4× büyütülmüş Orijinal + CLAHE + Sauvola 3'lü panel ve ilk 5 `rasm_adaylari`)*
  4. `metin_dogrula` *(sözlük/OOV çift yönlü akıllı öneriler, morfoloji, ricâl/tarih tutarlılığı ve çift okuma konsensüs hizalama)*
  5. `rasm_ara` *(hat türüne, yüzyıla, `belge_turu` ve `fon_kodu` önseline duyarlı, katı rasm katmanı öncelikli aday arama ve eksik harf bulanık geri kazanımı)*
  6. `bilgi_bankasi_ara` *(açık sözlük, diplomatik kalıplar ve siyâkat araması)*
  7. `yer_adi_ara` *(tarihî Osmanlı yer adları dizini)*
  8. `ibare_ara` *(Osmanlıca ibare ve terkip araması)*
  9. `olcu_sikke_fon_ara` *(BOA fon kodları, elkâb-ı resmiyye ve ölçü/sikke birimleri)*
  10. `siyakat_coz` *(siyâkat sayı ve miktar çözümleme)*
  11. `ebced_hesapla` *(ebced ve tarih düşürme hesabı)*
  12. `takvim_cevir` *(Hicrî–Rûmî–Milâdî dönüşüm ve çapraz tutarlılık)*
  13. `satir_rasm_coz` *(satır-boyu Beam-Search / Viterbi rasm çözümleme + katmanlı FST)*
  14. `duzeltme_kaydet` *(ayrı `feedback.db` aktif öğrenme düzeltme belleği)*
  15. `satir_htr_oku` *(isteğe bağlı yerel HTR modeli: Azra, Qwen-LoRA, CHURRO-3B, Kraken + güven-kapılı çıktı)*
  16. `gorsel_kelime_ara` *(görsel paleografya bankasında kelime/rasm/dHash kesit arama)*
  17. `pagexml_iiif_islem` *(PAGE-XML 2013/2019, ALTO-XML v4 dışa/içe aktarım ve SSRF korumalı IIIF v2/v3 manifest çözümleme)*
- **Yeni v3.1.1 Doğruluk Yetenekleri:**
  - `belge_hazirla`: `extract_red_ink_surh` (HSV+LAB sürh/kırmızı mürekkep ayrıştırma) ve `oto_yon=True` (0/90 kaba yönelim düzeltme).
  - `satir_bol`: isteğe bağlı `backend="yolo"` (`OSMANLICA_YOLO_LINE_MODEL`) ve `--pagexml` dışa aktarım.
  - `rasm_ara` / `satir_rasm_coz`: `belge_varliklari` belge-içi varlık önbelleği (`<= 3.5`, katı rasm katmanı önceliği korunur).
  - `metin_dogrula`: `okumalar` N-yönlü konsensüs oylama, 36 padişah dâhil 1.308 Osmanlı & yabancı ricâl kronolojisi, Arapça kırık çoğullar ve `diplomatik_yapi` şablon kontrolü.
  - `siyakat_coz`: `kalemler` + `beyan_edilen_yekun` ile *yekûn* toplam sağlaması ve tek-kalemlik basamak/karışıklık teşhisi.
  - `muhur_eslestir.py`: dönmeye dayanıklı radyal/polar parmak izi ve isteğe bağlı `seal` (`ottoman-seal-embeddings`) / `dinov2` backend.
  - `neural_lm.py`: isteğe bağlı `--task translit` (`enesyila/Ota-Translit-Qwen3.5-4B` iki aşamalı transliterasyon kancası).
- **Yerel CLI Araçları (`scripts/`):** `belge_hazirla.py` (`--arka-kusma-temizle`), `satir_bol.py` (`--poligon-maske`), `post_ocr_dogrula.py`, `rasm_ara.py`, `rasm_scoring_v252.py`, `feedback_memory.py`, `yer_adi_ara.py`, `ibare_ara.py`, `olcu_sikke_fon.py`, `siyakat.py`, `ebced_hesapla.py`, `takvim_cevir.py`, `otonom_latinize.py`, `eval_metrics.py`
- **Kılavuzlar (`references/`):** `1_Diplomatik_ve_Paleografya_El_Kitabi.md`, `transkripsiyon_ve_paleografya_kilavuzu.md`, `SISTEM_TALIMATI_PROMPT.md`, `hat_atlasi.md`, `hat_atlasi.json`, `siyakat/algoritma.md`, `siyakat/bitisik-yazim.md`, `siyakat/isaret-katalogu.md`, `siyakat/okuma-proseduru.md`

Yalıtılmış satır bölütleme için `OSMANLICA_KRAKEN_YOLO_PYTHON` değişkenini Kraken veya Ultralytics kurulu ortamdaki Python çalıştırılabilir dosyasının tam yoluna ayarlayın. `OSMANLICA_YOLO_LINE_MODEL` yerel YOLO ağırlık dosyasını göstermelidir.
