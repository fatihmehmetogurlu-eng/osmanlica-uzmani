# Açık Veri Lisansları ve Atıf Bildirimleri (`LICENSE_NOTICES.md`)

**Osmanlıca Uzmanı** yazılım kaynak kodu, betikleri ve kurulum araçları **MIT Lisansı** (`LICENSE`) ile dağıtılır.  
GitHub Release paketi olarak dağıtılan yerel açık bilgi bankası (`osmanlica_public_kb.db.gz`) ise **kod lisansından ayrı olarak** aşağıdaki doğrulanmış açık lisanslı veri setlerini, açık tarihî derlem istatistiklerini ve olgusal referans tablolarını içerir.

> **Lisans ve Kullanım Notu (v3.2.0):** Bilgi bankası (`osmanlica_public_kb.db.gz`) ücretsiz, ticari olmayan akademik, eğitim ve kişisel araştırma kullanımı için **tek ve en kapsamlı açık sürüm** olarak sunulmaktadır. Yazılım kodunun kendisi (veritabanı hariç) MIT Lisansı kapsamındadır. `v3.2.0` ile genişletilen `rical_kronoloji` (1.175 Osmanlı & yabancı şahsiyet) **Wikidata (CC0 1.0)** ve olgusal tarihsel kronoloji verilerinden; `boa_fon_kodlari` (308 resmî kod) ve ek `diplomatik_kaliplar` (+18 kalıp) saf olgusal kayıtlardan oluşur. Veritabanında yer alan `CC BY-NC 4.0` kaynakları (`OTC-Corpus`, `Ottoman-Gazetteer`, `ottoman-place-names-gazetteer`, `HisTR`, `ota-bible-parallel`) nedeniyle veritabanının bütünü yalnızca **ticari olmayan (NonCommercial)** kullanım içindir; `CC BY-SA 4.0` kaynaklarının atıf ve aynı lisansla paylaşım yükümlülükleri korunur.

---

## 1. Doğrulanmış Açık Veri Setleri, Lisansları ve Kaynakları

1. **Wiktionary Ottoman Turkish (Kaikki.org JSONL)**
   - **Lisans:** Creative Commons Attribution-ShareAlike 4.0 International (**CC BY-SA 4.0**)
   - **Kaynak Bağlantısı:** https://kaikki.org/dictionary/Ottoman%20Turkish/
   - **Sürüm / Referans:** Kaikki.org Ottoman Turkish Wiktionary export (2025/2026)
   - **Kullanım:** Açık sözlük maddeleri (`sozluk`) ve Osmanlıca ibareler (`osmanlica_ibareler`).
   - **Koşullar:** Atıf ve Aynı Lisansla Paylaşma (ShareAlike) zorunludur.

2. **Universal Dependencies — `UD_Ottoman_Turkish-BOUN`**
   - **Lisans:** Creative Commons Attribution-ShareAlike 4.0 International (**CC BY-SA 4.0**)
   - **Kaynak Bağlantısı:** https://github.com/UniversalDependencies/UD_Ottoman_Turkish-BOUN (`LICENSE.txt`)
   - **Sürüm / Referans:** Boğaziçi Üniversitesi BUCOLIN UD_Ottoman_Turkish-BOUN (`master`)
   - **Kullanım:** Açık sözlük maddeleri (`sozluk`), ibareler (`osmanlica_ibareler`) ve istatistiksel kelime/bigram sayımları.
   - **Koşullar:** Atıf ve Aynı Lisansla Paylaşma (ShareAlike) zorunludur.

3. **TurkOpenDataOrg — `Ottoman2Turkish_dictionary`**
   - **Lisans:** **Apache License 2.0** (`license:apache-2.0`)
   - **Kaynak Bağlantısı:** https://huggingface.co/datasets/TurkOpenDataOrg/Ottoman2Turkish_dictionary
   - **Sürüm / Commit:** `f8f1d49517592ba9435a461984e06662cd42ab34` (Hugging Face)
   - **Kullanım:** Açık sözlük maddeleri (`sozluk`) ve ibareler (`osmanlica_ibareler`).
   - **Koşullar:** Apache-2.0 atıf ve lisans bildirimi korunur.

4. **Dilâçar — `ottoDict.csv` (`joom/dilacar`)**
   - **Lisans:** **MIT License** (`spdx_id: MIT`)
   - **Kaynak Bağlantısı:** https://github.com/joom/dilacar
   - **Sürüm / Referans:** `joom/dilacar` (`ottoDict.csv`, Joomy Korkut)
   - **Kullanım:** Açık Osmanlıca imla sözlüğü maddeleri (`sozluk`) ve ibareler (`osmanlica_ibareler`).
   - **Koşullar:** MIT telif ve lisans bildirimi korunur.

5. **Ottoman Gazetteer — `whanley/Ottoman-Gazetteer` (`data/1530-places`)**
   - **Lisans:** Creative Commons Attribution-NonCommercial 4.0 International (**CC BY-NC 4.0**)
   - **Kaynak Bağlantısı:** https://github.com/whanley/Ottoman-Gazetteer (`LICENSE.md`, `data/1530-places`)
   - **Sürüm / Referans:** Will Hanley, *Ottoman-Gazetteer* (`master`, 1530 Tahrir yerleşim kayıtları)
   - **Kullanım:** Tarihî Osmanlı yerleşim yer adları (`yer_adlari`, 126.789 kayıt).
   - **Koşullar:** Atıf zorunludur; **ticari kullanım yasaktır (NonCommercial)**.

6. **BUCOLIN — `HisTR` (17.–19. yy Tarihsel Türkçe NER Derlemi — Yalnızca Academic)**
   - **Lisans:** Creative Commons Attribution-NonCommercial 4.0 International (**CC BY-NC 4.0**)
   - **Kaynak Bağlantısı:** https://huggingface.co/datasets/BUCOLIN/HisTR
   - **Sürüm / Commit:** `a389dee38bba0cd9f02f5705aa530cf39e13b880` (`train` bölümü; `in/out test` held-out hariç)
   - **Kullanım:** Tarihî yer adları (`yer_adlari`) ve tarihsel kurum/ibare kayıtları (`osmanlica_ibareler`).
   - **Koşullar:** Atıf zorunludur; **ticari kullanım yasaktır (NonCommercial)**.

7. **Universal Dependencies — `UD_Ottoman_Turkish-DUDU` (Academic & Commercial)**
   - **Lisans:** Creative Commons Attribution-ShareAlike 4.0 International (**CC BY-SA 4.0**)
   - **Kaynak Bağlantısı:** https://github.com/UniversalDependencies/UD_Ottoman_Turkish-DUDU
   - **Sürüm / Commit:** `395f5bb2f1cd` (`train+dev` bölümleri; `test` held-out hariç)
   - **Kullanım:** Akademik transkripsiyon Latin bigram/trigram ve kelime tanıklıkları.

8. **BUCOLIN — `RuznamceNER` (Academic & Commercial)**
   - **Lisans:** **Apache License 2.0**
   - **Kaynak Bağlantısı:** https://huggingface.co/datasets/BUCOLIN/RuznamceNER
   - **Sürüm / Commit:** `accbd3530a61` (`train+dev` bölümleri; `test` held-out hariç)
   - **Kullanım:** Arşiv belge dil istatistikleri (`latin_bigram`, `latin_trigram`, `donem_kelime_frekans`) ve tarihî yer adları (`yer_adlari`).

9. **OpenITI — `MAKHZAN-Ottoman-Lines` (Academic & Commercial)**
   - **Lisans:** Creative Commons Attribution 4.0 International (**CC BY 4.0**)
   - **Kaynak Bağlantısı:** https://huggingface.co/datasets/OttomanNLP/OpenITI-MAKHZAN-Ottoman-Lines
   - **Sürüm / Referans:** `train` bölümü (`test` held-out hariç)
   - **Kullanım:** Arap harfli el yazması/matbu satır kelime frekansları, bigram/trigram ve tanıklanmış Osmanlıca yazılışlar.

10. **Wikidata — Tarihî Osmanlı İdari Birimleri (Academic & Commercial)**
    - **Lisans:** **CC0 1.0 Universal (Public Domain Dedication)**
    - **Kaynak Bağlantısı:** https://www.wikidata.org/ (`Q12560` Osmanlı Devleti vilayet/sancak/kaza/eyalet sorgusu, 2026-12-26)
    - **Kullanım:** Doğrulanmış tarihî Osmanlı idari birimleri (`yer_adlari`, modern rastgele kayıtlar hariç).

11. **BUCOLIN — `OTC-Corpus` (Yalnızca Academic)**
    - **Lisans:** Creative Commons Attribution-NonCommercial 4.0 International (**CC BY-NC 4.0**)
    - **Kaynak Bağlantısı:** https://huggingface.co/datasets/BUCOLIN/OTC-Corpus
    - **Sürüm / Commit:** `c8a8e82c6fc4` (61 benzersiz eğitim eseri; `whole_corpus.txt`, 1 yakın mükerrer ve 5 held-out test eseri hariç)
    - **Kullanım:** Tarihî Latin bigram, trigram, dönemsel kelime frekansı (`ppm_frekans`) ve tanıklanmış/nadir kelime biçimleri.
    - **Koşullar:** Atıf zorunludur; **ticari kullanım yasaktır (NonCommercial)**; Commercial profilde **0** kayıt.

12. **OttomanNLP — `ottoman-place-names-gazetteer` (Yalnızca Academic)**
    - **Lisans:** Creative Commons Attribution-NonCommercial 4.0 International (**CC BY-NC 4.0**)
    - **Kaynak Bağlantısı:** https://huggingface.co/datasets/OttomanNLP/ottoman-place-names-gazetteer
    - **Sürüm / Referans:** `train.parquet` (22.419 ham / 21.538 tekil Osmanlıca–transkripsiyon yer adı çifti)
    - **Kullanım:** Tarihî Osmanlı yer adları (`yer_adlari`, eksik Arap harfli yazılış tamamlama + rasm/paleo indeks).
    - **Koşullar:** Atıf zorunludur; **ticari kullanım yasaktır (NonCommercial)**; Commercial profilde **0** kayıt.

13. **OttomanNLP — `Akis-Ottoman-Dataset` (Academic & Commercial)**
    - **Lisans:** **Apache License 2.0**
    - **Kaynak Bağlantısı:** https://huggingface.co/datasets/OttomanNLP/Akis-Ottoman-Dataset
    - **Sürüm / Referans:** 8.036 satır Latin transkripsiyon (`text` sütunu)
    - **Kullanım:** İstatistiksel dil modelleri (`latin_bigram`, `latin_trigram`).

---

## 2. Türetilmiş İstatistikler (`kelime_frekans`, `kelime_bigram`, `latin_bigram`) ve Olgusal Referans Tabloları

- **İstatistiksel 1-gram / 2-gram Modelleri (`kelime_frekans`, `kelime_bigram`, `latin_bigram`):** Özel veritabanından kopyalanmaz; **sıfırdan yalnızca aşağıdaki 7 doğrulanmış açık lisanslı / 19. yüzyıl kamu malı kaynaktan** deterministik olarak üretilir (`ottoman-ledger`, `anadolu-ocr-corpus`, `evliya-celebi-ocr`, `Anadil` veya özel kitap katkısı **%0**'dır):
  1. `UniversalDependencies/UD_Ottoman_Turkish-BOUN` — **CC BY-SA 4.0** (`https://github.com/UniversalDependencies/UD_Ottoman_Turkish-BOUN`)
  2. `BUCOLIN/HisTR` — **CC BY-NC 4.0** (`https://huggingface.co/datasets/BUCOLIN/HisTR`)
  3. `OttomanNLP/CHURRO-Ottoman-Turkish-Subset` — **CC BY 4.0** (alt küme kartı; ancak ana Stanford CHURRO deposu araştırma/ticari-olmayan kısıt bildirimi içerdiğinden bu veritabanı zaten **CC BY-NC 4.0** akademik profil altında dağıtılmaktadır) (`https://huggingface.co/datasets/OttomanNLP/CHURRO-Ottoman-Turkish-Subset`)
  4. `OttomanNLP/OsmanlicaEkmekveNisastaKitabi` — **CC BY 4.0** (`https://huggingface.co/datasets/OttomanNLP/OsmanlicaEkmekveNisastaKitabi`)
  5. `enesyila/ota-bible-parallel` — **CC BY-NC 4.0** (`https://huggingface.co/datasets/enesyila/ota-bible-parallel`)
  6. `Wiktionary Ottoman Turkish (Kaikki.org)` — **CC BY-SA 4.0** (`https://kaikki.org/dictionary/Ottoman%20Turkish/`)
  7. **19. Yüzyıl Kamu Malı (Public Domain) Metinler:** *1876 Kanûn-ı Esâsî* (`tillgrallert/kanun-i-esasi` TEI XML), Ahmed Vefik Paşa *Lehçe-i Osmânî* (1876, yazar ö. 1891) ve Muallim Nâcî *Lügat-ı Nâcî* (1893, yazar ö. 1893).
  - Bu tablolardan türetilen tanıklanmış kelime ve ibare biçimleri (`Open Historical Corpora`) **sözlük anlamı içermez** (`anlam = ""`).
### 2b. Dokuz Olgusal Referans Tablosunun Tablo Bazında Köken ve Lisans Dökümü

Aşağıdaki 9 tablo özel kitaplardan doğrudan sayfa/alıntı içermez; kamuya açık tarihsel, bürokratik, gramatikal ve matematiksel olgulardan proje ekibi tarafından derlenmiş olup **MIT Lisansı** altında yazılım paketiyle birlikte sunulur:

1. **`diplomatik_kaliplar` (2.036 kayıt):** Standart Osmanlı bürokratik inşa kalıpları (davet, elkâb, dua, tekit, tarih formülleri); anonim tarihî formüller, özel kitap metni içermez.
2. **`boa_fon_kodlari` (159 kayıt):** Cumhurbaşkanlığı Devlet Arşivleri Başkanlığı kamuya açık resmî fon kodları ve dönem/hat özetleri.
3. **`olcu_sikke_birimleri` (26 kayıt):** Standart Osmanlı ağırlık, uzunluk, hacim ve para birimlerinin metrik dönüşüm katsayıları.
4. **`rical_kronoloji` (212 kayıt):** 36 Osmanlı padişahı ile başlıca sadrazam, şeyhülislâm, kaptan-ı deryâ ve nâzırların kamuya açık Hicrî/Milâdî saltanat ve görev tarih aralıkları.
5. **`elkab_resmiyye` (26 kayıt):** Resmî Osmanlı hitap ve unvan (elkâb) sınıflandırmaları.
6. **`osmanlica_ekler_morfoloji` (75 kayıt):** Standart Osmanlı Türkçesi çekim, yapım ve klasik bağ-fiil eki kuralları (Arap harfli ve Latin biçimleriyle).
7. **`siyakat_isaretleri` (101 kayıt):** Siyâkat rakam işaretlerinin sayısal değer, sınıf ve bileşim tablosu (matematiksel çözümleme kataloğu).
8. **`siyakat_ve_rumuzat` (270 kayıt):** Maliye ve tahrir defterlerinde kullanılan yaygın siyâkat rumuz ve kısaltmalarının olgusal listesi.
9. **`siyakat_tahrir_sozlugu` (45 kayıt):** Temel tahrir/maliye terimleri (hâne, mücerred, bâd-ı hevâ vb.) kısa karşılık tablosu.

> **Şeffaflık Notu:** Bu 9 olgusal tablo için keyfi `CC0 1.0` iddiası yapılmamaktadır; derleme/şema emeği proje tarafından **MIT** kapsamında yayımlanır ve özel kaynak atfı/alıntısı içermez.

---

## 3. Çevrimiçi Sözlük Referansı

- **Kubbealtı Lugatı (`https://lugatim.com/`):** Veri kazıma (scraping), önbellekleme veya toplu kopyalama **yapılmaz**. Yalnızca yerel açık sözlükte anlamı bulunmayan kelimeler ve şüpheli alternatif okumalar için kullanıcıya doğrudan resmî web sayfasına giden referans bağlantısı (`https://lugatim.com/s/<kelime>`) sunulur.

---

## 4. İsteğe Bağlı Açık HTR ve Sinirsel Dil Modelleri (Paketle Dağıtılmaz)

Aşağıdaki modeller pakete **gömülmez**; yalnızca kullanıcı isteğe bağlı `.venv_htr` (`requirements-htr.txt`) ortamını kurup ilgili aracı çağırdığında Hugging Face üzerinden indirilir:

1. **`OttomanNLP/Azra-1-Mini-0.8b`** — **Apache License 2.0**
   - **URL:** https://huggingface.co/OttomanNLP/Azra-1-Mini-0.8b
   - **Sabit Revision:** `7c1c429e9f3d3bad1d59b6ef802264f694b171be`
   - **Kullanım:** İsteğe bağlı satır bazlı Arap harfli HTR (`satir_htr_oku`).
2. **`enesyila/ota-roberta-base`** — **CC BY-NC 4.0** (Ticari olmayan akademik kullanım)
   - **URL:** https://huggingface.co/enesyila/ota-roberta-base
   - **Sabit Revision:** `e72330cba4d92be65609b346ec9ea22d620a7fed`
3. **`enesyila/ota-roberta-base-kadisicilleri`** — **CC BY-NC 4.0** (Ticari olmayan akademik kullanım)
   - **URL:** https://huggingface.co/enesyila/ota-roberta-base-kadisicilleri
   - **Sabit Revision:** `635dfbe4b332bf8f73a85778a92896e5fcd0293f`
4. **`enesyila/ota-mdeberta-v3-base-ner`** — **CC BY-NC 4.0** (Ticari olmayan akademik kullanım)
   - **URL:** https://huggingface.co/enesyila/ota-mdeberta-v3-base-ner
   - **Sabit Revision:** `465d423b9992aa5cc24978184615f499663d26bf`
5. **`stanford-oval/churro-3B`** — İsteğe bağlı tarihî belge OCR/HTR VLM arka ucu (`satir_htr_oku` `backend="churro"`, araştırma/kaynak model kartı koşullarına tabidir)
   - **URL:** https://huggingface.co/stanford-oval/churro-3B
6. **`enesyila/Ota-Translit-Qwen3.5-4B`** — İsteğe bağlı iki aşamalı Arap harfli → Latin transliterasyon arka ucu (`neural_lm.py --task translit`, model kartı / ticari olmayan akademik kullanım koşullarına tabidir)
   - **URL:** https://huggingface.co/enesyila/Ota-Translit-Qwen3.5-4B
7. **`enesyila/ottoman-seal-embeddings`** & **`enesyila/yolo26s_ottoman_printed_line`** — İsteğe bağlı mühür embedding (`muhur_eslestir.py`) ve satır tespit (`satir_bol.py --backend yolo`) kancaları (yalnızca yerel önbellekten yüklenir; model kartı lisanslarına tabidir).

> **Ticari Kullanım Uyarısı:** Helsinki modellerini (`enesyila/*`) ticari ortamlarda indirmeyin veya kullanmayın; `OSMANLICA_NEURAL_LM_DISABLE=1` ile devre dışı bırakılabilir.

---

## 5. Açık Pakete Bilinçli Olarak Dahil Edilmeyenler

- Lisansı belirsiz veya eksik olan veri setleri (ör. açık lisans kartı bulunmayan kelime listeleri).
- Telifli modern sözlükler, akademik kitap metinleri, telifli transkripsiyon alıntıları ve özel arşiv kayıtları.
