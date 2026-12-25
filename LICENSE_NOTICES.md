# Açık Veri Lisansları ve Atıf Bildirimleri (`LICENSE_NOTICES.md`)

**Osmanlıca Uzmanı** yazılım kaynak kodu, betikleri ve kurulum araçları **MIT Lisansı** (`LICENSE`) ile dağıtılır.  
GitHub Release paketi olarak dağıtılan yerel açık bilgi bankası (`osmanlica_public_kb.db.gz`) ise **kod lisansından ayrı olarak** aşağıdaki doğrulanmış açık lisanslı veri setlerini, açık tarihî derlem istatistiklerini ve olgusal referans tablolarını içerir.

> **Önemli Ticari Kullanım Notu:** Bilgi bankasındaki `yer_adlari` (`Ottoman-Gazetteer` ve `BUCOLIN/HisTR`) kayıtları **CC BY-NC 4.0** (Ticari Olmayan — NonCommercial) lisansı altındadır. Bu nedenle `osmanlica_public_kb.db` veritabanının **bütünü yalnızca ticari olmayan akademik, eğitim ve kişisel araştırma amaçlı kullanım ve yeniden dağıtım için** sunulmaktadır. Yazılım kodunun kendisi (veritabanı hariç) MIT Lisansı kapsamındadır.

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

6. **BUCOLIN — `HisTR` (17.–19. yy Tarihsel Türkçe NER Derlemi)**
   - **Lisans:** Creative Commons Attribution-NonCommercial 4.0 International (**CC BY-NC 4.0**)
   - **Kaynak Bağlantısı:** https://huggingface.co/datasets/BUCOLIN/HisTR
   - **Sürüm / Commit:** `a389dee38bba0cd9f02f5705aa530cf39e13b880` (Boğaziçi Üniversitesi BUCOLIN)
   - **Kullanım:** Tarihî yer adları (`yer_adlari`) ve tarihsel kurum/ibare kayıtları (`osmanlica_ibareler`).
   - **Koşullar:** Atıf zorunludur; **ticari kullanım yasaktır (NonCommercial)**.

---

## 2. Türetilmiş İstatistikler (`kelime_frekans`, `kelime_bigram`, `latin_bigram`) ve Olgusal Referans Tabloları

- **İstatistiksel 1-gram / 2-gram Modelleri (`kelime_frekans`, `kelime_bigram`, `latin_bigram`):** Özel veritabanından kopyalanmaz; **sıfırdan yalnızca aşağıdaki 7 doğrulanmış açık lisanslı / 19. yüzyıl kamu malı kaynaktan** deterministik olarak üretilir (`ottoman-ledger`, `anadolu-ocr-corpus`, `evliya-celebi-ocr`, `Anadil` veya özel kitap katkısı **%0**'dır):
  1. `UniversalDependencies/UD_Ottoman_Turkish-BOUN` — **CC BY-SA 4.0** (`https://github.com/UniversalDependencies/UD_Ottoman_Turkish-BOUN`)
  2. `BUCOLIN/HisTR` — **CC BY-NC 4.0** (`https://huggingface.co/datasets/BUCOLIN/HisTR`)
  3. `OttomanNLP/CHURRO-Ottoman-Turkish-Subset` — **CC BY 4.0** (`https://huggingface.co/datasets/OttomanNLP/CHURRO-Ottoman-Turkish-Subset`)
  4. `OttomanNLP/OsmanlicaEkmekveNisastaKitabi` — **CC BY 4.0** (`https://huggingface.co/datasets/OttomanNLP/OsmanlicaEkmekveNisastaKitabi`)
  5. `enesyila/ota-bible-parallel` — **CC BY-NC 4.0** (`https://huggingface.co/datasets/enesyila/ota-bible-parallel`)
  6. `Wiktionary Ottoman Turkish (Kaikki.org)` — **CC BY-SA 4.0** (`https://kaikki.org/dictionary/Ottoman%20Turkish/`)
  7. **19. Yüzyıl Kamu Malı (Public Domain) Metinler:** *1876 Kanûn-ı Esâsî* (`tillgrallert/kanun-i-esasi` TEI XML), Ahmed Vefik Paşa *Lehçe-i Osmânî* (1876, yazar ö. 1891) ve Muallim Nâcî *Lügat-ı Nâcî* (1893, yazar ö. 1893).
  - Bu tablolardan türetilen tanıklanmış kelime ve ibare biçimleri (`Open Historical Corpora`) **sözlük anlamı içermez** (`anlam = ""`).
- **Olgusal Tarihî ve Paleografik Referans Tabloları (`diplomatik_kaliplar`, `siyakat_isaretleri`, `siyakat_ve_rumuzat`, `siyakat_tahrir_sozlugu`, `boa_fon_kodlari`, `osmanlica_ekler_morfoloji`, `rical_kronoloji`, `elkab_resmiyye`, `olcu_sikke_birimleri`):** Proje ekibi tarafından kamuya açık tarihsel/gramatikal olgulardan derlenmiştir (MIT).

---

## 3. Çevrimiçi Sözlük Referansı

- **Kubbealtı Lugatı (`https://lugatim.com/`):** Veri kazıma (scraping), önbellekleme veya toplu kopyalama **yapılmaz**. Yalnızca yerel açık sözlükte anlamı bulunmayan kelimeler ve şüpheli alternatif okumalar için kullanıcıya doğrudan resmî web sayfasına giden referans bağlantısı (`https://lugatim.com/s/<kelime>`) sunulur.

---

## 4. Açık Pakete Bilinçli Olarak Dahil Edilmeyenler

- Lisansı belirsiz veya eksik olan veri setleri (ör. açık lisans kartı bulunmayan kelime listeleri).
- Telifli modern sözlükler, akademik kitap metinleri, telifli transkripsiyon alıntıları ve özel arşiv kayıtları.
