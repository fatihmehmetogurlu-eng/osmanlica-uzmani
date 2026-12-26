# Osmanlı Hat Türleri Ligatür ve Paleografik Dikkat Atlası (`hat_atlasi.md`)

Bu atlas, belge çözümleme sırasında ilgili hat türünde en sık görülen nokta düşmesi, diş kaynaşması ve kuyruk karışması hatalarını önlemek için hızlı başvuru kartlarını içerir. `belge_hazirla` ve `satir_bol` araçlarına `hat_turu` verildiğinde ilgili kart otomatik olarak yanıta eklenir.

## 1. Rik'a (`rika`)
- **Eğim:** Sağdan sola hafif eğimli; satır sonu çoğu zaman hafif yukarı veya aşağı döner.
- `ن/ب/ت/ث/ی` dişleri çizgiye kaynaşır; son `ن` noktası çengele birleşir.
- `س/ش` dişsiz düz çekilir; `پ/چ/ژ/گ` üç noktası ters açı (`^`) veya tek çizgidir.
- `ف/ق` son noktası kuyruk bükümüne kaynaşır; `لم` ile `كم` bağlamdan ayrılır.

## 2. Divânî / Celî Divânî (`divani`)
- **Eğim:** Sefine (kayıksı) kıvrımlı; satır sonları belirgin biçimde yukarı kalkar.
- `ا، د، ذ، ر، ز، و` harfleri sonraki harfe yapışabilir (*gayr-ı muttasılın ittisali*).
- Üst satır kuyruğunu alt satır noktası sanmamak için `satir_bol(poligon_maske=True)` kullanın.

## 3. Siyâkat (`siyakat`)
- Noktasız, sıkışık, kuyrukları küt bırakılmış maliye/tahrir hattıdır.
- Tüm sayısal ifadeleri mutlaka `siyakat_coz` ile sağdan sola doğrulayın.
- `rasm_ara(..., hat_turu="siyakat")` ve `satir_rasm_coz` ile tahrir kalıplarından doğrulama yapın.

## 4. Ta'lîk / Nesta'lîk (`talik`)
- Kelime grupları sağ-üstten sol-alta istiflenir.
- `س/ش` dişsiz uzun yay; `ف/ق/ه/م` gözleri kapanabilir.

## 5. Nesih / Sülüs (`nesih`)
- Taban çizgisi dengeli, noktalar belirgindir.
- Harekeleri ve mürekkep kusması lekelerini nokta sanmamak için `belge_hazirla(arka_kusma_temizle=True)` kullanın.

## 6. Matbu (`matbu`)
- Kırık klişe nedeniyle `ن↔ت`, `ب↔پ`, `ز↔ر`, `ف↔ق` karışabilir.
- Çift sütunlu veya dipnotlu sayfalarda `satir_bol(sutun_algila=True)` kullanın.
