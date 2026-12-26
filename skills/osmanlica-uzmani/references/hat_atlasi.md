# Osmanlı Hat Türleri Ligatür ve Paleografik Dikkat Atlası (`hat_atlasi.md`)

Bu atlas, belge çözümleme sırasında ilgili hat türünde en sık görülen nokta düşmesi, diş kaynaşması, harf biçimi değişimi ve kuyruk karışması hatalarını önlemek için hızlı başvuru kartlarını içerir. `belge_hazirla` ve `satir_bol` araçlarına `hat_turu` verildiğinde ilgili kart otomatik olarak yanıta eklenir.

## 1. Rik'a (`rika`)
- **Eğim:** Sağdan sola aşağı hafif eğimli; satır sonu çoğu zaman hafif yukarı veya aşağı döner.
- **Kritik Dikkat:** `ن/ب/ت/ث/ی` dişleri çizgiye kaynaşır, son `ن` noktası çengele birleşir; `س/ش` dişsiz düz çekilir; `پ/چ/ژ/گ` üç noktası ters açı (`^`) veya tek çizgidir; `ف/ق` son noktası kuyruğa kaynaşır; `لم` ile `كم` bağlamdan ayrılır.
- **Belge Türleri:** Arzuhal, tezkire, tahrirat, mazbata, müzekkire, nüfus ve evlenme kayıtları.

## 2. Divânî (`divani`)
- **Eğim:** Sefine (kayıksı) kıvrımlı; satır sonları belirgin biçimde yukarı kalkar.
- **Kritik Dikkat:** `ا، د، ذ، ر، ز، و` harfleri sonraki harfe yapışabilir (*gayr-ı muttasılın ittisali*). Üst satır kuyruğunu alt satır noktası sanmamak için `satir_bol(poligon_maske=True)` kullanın.
- **Belge Türleri:** Ferman, berat, hüküm, buyruldu, mühimme ve ahkâm kayıtları.

## 3. Siyâkat (`siyakat`)
- **Eğim:** Noktasız, sıkışık, kuyrukları küt bırakılmış kırık maliye/tahrir hattıdır.
- **Kritik Dikkat:** Tüm sayısal ifadeleri mutlaka `siyakat_coz` ile sağdan sola doğrulayın; `rasm_ara(..., hat_turu="siyakat")` ve `satir_rasm_coz` ile tahrir kalıplarından doğrulama yapın.
- **Belge Türleri:** Tapu tahrir defteri, rûznâmçe, muhasebe ve maliye icmalleri, evkaf defterleri.

## 4. Ta'lîk / Nesta'lîk (`talik`)
- **Eğim:** Kelime grupları sağ-üstten sol-alta istiflenir.
- **Kritik Dikkat:** `س/ش` dişsiz uzun yay; `ف/ق/ه/م` gözleri kapanabilir; okuma sırası sağ-üstten sol-alta doğrudur.
- **Belge Türleri:** Şer'iyye sicili, fetva, kadı ilâmı, vakfiye, edebî metinler.

## 5. Nesih (`nesih`)
- **Eğim:** Taban çizgisi dengeli, noktalar belirgindir.
- **Kritik Dikkat:** Harekeleri ve mürekkep kusması lekelerini nokta sanmamak için `belge_hazirla(arka_kusma_temizle=True)` kullanın.
- **Belge Türleri:** Hatt-ı hümâyûn, vakfiye, yazma kitaplar, resmî mektuplar.

## 6. Matbu (`matbu`)
- **Eğim:** Düzgün satır aralıkları, standart hurufat.
- **Kritik Dikkat:** Kırık klişe nedeniyle `ن↔ت`, `ب↔پ`, `ز↔ر`, `ف↔ق` karışabilir; çift sütunlu veya dipnotlu sayfalarda `satir_bol(sutun_algila=True)` kullanın.
- **Belge Türleri:** Gazete, mecmua, nizamname, tapu/ilân formları.

## 7. Celî Divânî (`divani_celi`)
- **Özellik:** İstifli, süslemeli ve harekeli yüksek divan hattıdır.
- **Kritik Dikkat:** Süsleme işaretlerini gerçek nokta sanmayın; istiflerde aşağıdan yukarı, sağdan sola okuyun.
- **Belge Türleri:** Nâme-i hümâyûn, ferman, berat, menşur, ahidnâme.

## 8. Sülüs (`sulus`)
- **Özellik:** Anıtsal ve dengeli hat; kitâbe ve levhalarda sıkça istifli yazılır.
- **Kritik Dikkat:** Tirfil, tırnak ve harekeleri nokta sanmayın; iç içe elif/lam gövdelerini blok blok çözümleyin.
- **Belge Türleri:** Cami/çeşme kitâbeleri, mezar taşı, levhalar.

## 9. İcâzet / Tevkî' (`icazet`)
- **Özellik:** Sülüs-Nesih karışımı, gayr-ı muttasıl harflerin birleşebildiği imza/icâzet hattıdır.
- **Belge Türleri:** İcâzetnâme, hattat ketebeleri, kitap ve vakfiye imzaları.

## 10. Kûfî (`kufi`)
- **Özellik:** Geometrik, köşeli ve çoğunlukla noktasız/harekesiz eski dönem hattıdır.
- **Kritik Dikkat:** Örgülü/çiçekli süslemeleri harf gövdesinden ayırıp bağlam odaklı okuyun.
- **Belge Türleri:** Erken dönem kitâbeler, sikkeler, mimari süslemeler.
