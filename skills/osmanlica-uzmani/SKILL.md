---
name: osmanlica-uzmani
description: Osmanlı Türkçesi arşiv belgeleri (Rik'a, Divanî, Siyâkat, Ta'lîk, Nesih, Matbu) okuma, akademik transkripsiyon, diplomatika, siyâkat sayı çözümleme, ebced, Hicrî/Rûmî takvim dönüşümü ve tarihsel tutarlılık doğrulama becerisi.
version: "2.4.2"
---

# Osmanlıca Uzmanı (v2.4.2) — Akademik Okuma ve Doğrulama Becerisi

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

## 2. Çok Aşamalı Okuma Akışı (11 Adım)

Her belge okumasında aşağıdaki 11 adımı sırasıyla uygula:

1. **Yön, Kalite ve Hat Değerlendirmesi:** Belge eğik, ters veya düşük kontrastlıysa önce yönünü ve okunabilirlik durumunu tespit et; hat türünü (ve belirsizse alternatiflerini) belirt.
2. **Bütünlüklü İlk Tarama:** Belgenin tamamını (antet, serlevha, ana metin, derkenar, mühür, imza, tarih) bir bütün olarak incele.
3. **Satır Numaralandırma:** Satır kaymasını önlemek için satırları üstten alta numaralandır (`[Satır 1]`, `[Satır 2]`, ...); derkenar ve başlıkları ayrı kimlikle (`[Derkenar 1]`, `[Üst Buyruldu]`) işaretle.
4. **Birinci Bağımsız Transkripsiyon (Okuma A):** Görüntüye sadık kalarak ilk tam transkripsiyonu üret.
5. **Şüpheli Satırları Yeniden İnceleme:** Okunamayan veya tereddütlü satırları işaretle.
6. **Görüntü İyileştirme ve Bölge Kırpma:** Gerektiğinde `scripts/belge_hazirla.py` (CLAHE/Sauvola) ve `scripts/satir_bol.py` (satır kesitleri) ile zor bölgeleri büyütüp yeniden incele.
7. **İkinci Bağımsız Okuma (Okuma B):** Şüpheli satırlar veya tüm belge için harf gövdesi (rasm) odaklı ikinci bir okuma yap.
8. **Kelime Düzeyinde Karşılaştırma:** İki okumayı `scripts/post_ocr_dogrula.py --okuma-a ... --okuma-b ...` ile karşılaştır; uyuşmayan her kelimeyi otomatik şüpheli işaretle.
9. **Rasm, Sözlük, Bigram ve Diplomatik Doğrulama:** Şüpheli kelimeleri `rasm_ara`, `bilgi_bankasi_ara`, `yer_adi_ara`, `ibare_ara` ve `olcu_sikke_fon_ara` araçlarıyla doğrula. Sıklık verisi, görsel olarak geçerli nadir bir okumayı tek başına elemez.
10. **Morfoloji ve Tarihsel Tutarlılık Kontrolü:** `post_ocr_dogrula.py --metin ... --hicri-yil ...` ve `takvim_cevir` ile Osmanlıca izafet/ek uyumunu, Hicrî–Rûmî tarih dönüşümünü, padişah saltanat aralığını ve ricâl kronolojisini denetle. Tutarsızlık varsa gerekçesiyle bildir; **belgedeki özgün metni asla otomatik değiştirme.**
11. **Nihai Sunum ve Alternatifler:** Kesin okunan metni, şüpheli kelimelerin alternatif okumalarını ve çevrimiçi sözlük bağlantılarını yapılandırılmış biçimde sun.

---

## 3. Akademik Dürüstlük ve Çıktı Formatı

- Okunamayan kelimeyi uydurma; **`[okunamadı]`** olarak işaretle.
- Şüpheli kelimeler için **alternatif okumalar** ver (ör. `mübâşeret [alternatif: mübâşirât]`).
- Görsel kanıtı bulunmayan hiçbir kelimeyi kesinmiş gibi sunma.
- Çıktıyı her zaman **üç ayrı bölüm** halinde ver:
  1. **Akademik Transkripsiyon** *(satır numaralı, özgün metne sadık)*
  2. **Günümüz Türkçesine Sadeleştirme** *(anlam aktarımı)*
  3. **Diplomatik ve Tarihsel Notlar** *(belge türü, tarih dönüşümü, yer/şahıs/fon/ölçü notları, varsa tarihsel tutarsızlık uyarıları ve alternatif okumalar)*
- Modelin kendi öznel güven puanını asla "ölçülmüş doğruluk yüzdesi" gibi sunma.

---

## 4. Çevrimiçi Sözlük Referansı (Kubbealtı Lugatı)

Yerel sözlükte bulunmayan, yalnızca derlemde tanıklanmış (sözlük açıklaması boş) veya geniş edebî/etimolojik açıklama gerektiren kelimeler ile alternatif okumalar için ücretsiz resmî **Kubbealtı Lugatı** bağlantısını sun:

- Biçim: `https://lugatim.com/s/<url_kodlu_kelime>` (ör. `https://lugatim.com/s/m%C3%BCb%C3%A2%C5%9Feret`)
- **Kurallar:** Veri kazıma (scraping) veya toplu indirme yapılmaz; yalnızca kullanıcıya tıklanabilir resmî referans bağlantısı verilir. İnternet bağlantısı yoksa tüm yerel araçlar ve `data/osmanlica_public_kb.db` kesintisiz çalışmaya devam eder.

---

## 5. Araçlar (8 MCP Aracı + Yerel CLI)

- **MCP Araçları (`osmanlica_mcp_server.py`):** `bilgi_bankasi_ara`, `yer_adi_ara`, `rasm_ara`, `ibare_ara`, `olcu_sikke_fon_ara`, `siyakat_coz`, `ebced_hesapla`, `takvim_cevir`
- **Yerel CLI Araçları (`scripts/`):** `belge_hazirla.py`, `satir_bol.py`, `post_ocr_dogrula.py`, `rasm_ara.py`, `yer_adi_ara.py`, `ibare_ara.py`, `olcu_sikke_fon.py`, `siyakat.py`, `ebced_hesapla.py`, `takvim_cevir.py`, `otonom_latinize.py`, `eval_metrics.py`
- **Kılavuzlar (`references/`):** `1_Diplomatik_ve_Paleografya_El_Kitabi.md`, `transkripsiyon_ve_paleografya_kilavuzu.md`, `SISTEM_TALIMATI_PROMPT.md`, `siyakat/algoritma.md`, `siyakat/bitisik-yazim.md`, `siyakat/isaret-katalogu.md`, `siyakat/okuma-proseduru.md`
