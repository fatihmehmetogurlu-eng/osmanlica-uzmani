# Arşivde Bitişik Yazım ve Bölütleme (Segmentasyon) Rehberi

> **Kritik Uyarı:** Siyâkat Rehberi'ın *Siyakat Sayıları* uygulamasında her işaret öğretim ve netlik amacıyla **müstakil (tek tek, ayrı)** gösterilmiştir. Oysa Osmanlı arşiv belgelerinde (maliye, tahrir, muhasebe, vakıf, tereke, gümrük ve rûznâmçe defterlerinde) kâtipler kalemi kâğıttan kaldırmadan hızla yazdıkları için bu işaretleri çoğu zaman **ufak bir bağlantı çizgisi (vasl / keşîde) ile birbirine bitiştirerek** yazarlar.

Bir yapay zekâ modeli veya araştırmacı, arşivdeki bitişik bir siyakat grubunu tek bir bilinmeyen sembol sanırsa ya da aradaki ufak bağlantı çizgisini müstakil bir rakam (`6` veya `1`) zannederse sayı tamamen yanlış okunur. Bu rehber, bitişik siyakat zincirlerini doğru **bölütlemek (segmentasyon)** için hazırlanmıştır.

---

## 1. Müstakil (Uygulama) ve Bitişik (Arşiv) Karşılaştırması

Uygulamanın kendi görsel veri setinde bile bu durumun doğrudan örnekleri mevcuttur. Aşağıdaki tabloda sağda müstakil parçalar, solda ise bunların arşiv usulü bitişik yazılmış hâlleri görülmektedir:

![Müstakil ve Bitişik Örnekler](../assets/tablo/bitisik-ornekler.png)

Çok basamaklı bir sayıda (`125.125 = 100 + 5 + 20000 + 100 + 5 + 20`) müstakil dizilim ile kalem kaldırmadan ufak çizgilerle bitiştirilmiş dizilim arasındaki fark şöyledir:

- **Müstakil görünüm (uygulama):**
  ![125.125 müstakil](../assets/tablo/ornek_125125_mustakil.png)
- **Ufak bağlantı çizgisiyle bitiştirilmiş görünüm (simülasyon):**
  ![125.125 bitişik](../assets/tablo/ornek_125125_bitisik.png)

---

## 2. Kâtipler İşaretleri Nasıl Bitiştirir? (3 Bitişme Tipi)

### Tip A — İnce Bağlantı Çizgisi (Kalem Kaydırması / Vasl)
Kâtip sağdaki işareti bitirdiğinde kalemi kâğıttan tamamen kaldırmaz; bir sonraki (soldaki) işaretin başlangıç noktasına geçerken kâğıt üzerinde **ince, kısa, yatay veya hafif çapraz bir geçiş çizgisi** bırakır.
- **Özelliği:** Asıl rakam gövdelerine göre genellikle **daha ince**, **daha az mürekkepli** veya iki ana gövde arasında "köprü" konumundadır.
- **En çok görüldüğü yerler:**
  - `YÜZLER → BİRLER` geçişi (ör. `100` [mie] halkasından `5` [hamse] veya `3` [selâse] gövdesine geçiş),
  - `BİRLER → ONLAR` geçişi (ör. `5` [hamse] veya `2` [isnân] tabanından `20`, `30`, `50` çanağına geçiş),
  - Binler grubundan birler grubuna geçiş (`…000` elf kuyruğunun sol ucundan yüzlük/birlik işarete uzanan ince çizgi).

### Tip B — Morfolojik Kaynaşma (Bileşik Glif Oluşumu)
Bazı birleşimlerde sağdaki işaret kendi kuyruğunu kaybeder veya şekil değiştirerek soldaki çarpanla tek gövde hâline gelir:
1. **`Taban + elf (1000)` kaynaşması (Bin Formları):**
   - Müstakil `20` (`20.png`) iki parçalı (`ع` + uzun yatay çanak) iken, `20.000` (`20000.png`) yazılırken sol çanağın içine doğrudan `elf` (`الـ`) dişleri biner.
   - `3.000` (`3000.png`), `4.000` (`4000.png`), `5.000` (`5000.png`), `6.000` (`6000.png`), `7.000` (`7000.png`), `8.000` (`8000.png`), `9.000` (`9000.png`) işaretlerinde birler rakamı sağ başta yer alır, taban çizgisi hiç kesilmeden ortada yukarı kıvrılıp solda `elf` kıvrımıyla biter.
   - `100.000` – `900.000` (`mie elf` … `tis'a mie elf`) grubunda sağda yüzlük işaret, hemen solunda (kimi zaman alttan ince bir tırnakla değerek) `elf` (`1000`) durur.
2. **`Sayı + merre mie elf (×100.000)` kaynaşması:**
   - Uygulamada kanonik algoritma `1.000.000` sayısını `10 + merremieelf`, `20.000.000` sayısını `200 + merremieelf` olarak parçalar.
   - Arşivde ise `10`, `20`, `30`… veya `100`, `200`… işaretinin sol kuyruğu doğrudan `merre mie elf` (`مـره مائه الف`) ibaresinin `mim` (`مـ`) harfine bir çizgiyle bağlanır (`1000000.png` .. `90000000000.png` görsellerine bakınız).

### Tip C — Son Uzatma / Kuyruk Çizgisi (Keşîde / Mîzân Kuyruğu)
Siyakat sayısının **en solundaki** son işaretten sonra kâtip, satırı doldurmak veya sayının bittiğini göstermek (sahtecilikle sonradan rakam eklenmesini önlemek) amacıyla çizgiyi sola doğru uzatabilir ya da aşağı/yukarı küçük bir çengel atabilir.
- **Kural:** Sayının en sol ucundaki uzun düz uzatma yeni bir `6` veya `60` rakamı değildir; son rakamın (`20`, `60`, `1000`, `merremieelf` vb.) doğal bitiş kuyruğudur.

---

## 3. En Sık Yapılan 5 Bölütleme Hatası ve Önleme Kuralları

### Tuzak 1: Bağlantı çizgisini `6` (`sitte`) sanmak
- **Neden olur?** Müstakil `6` (`6.png`) kısa yatay bir çizgidir (`_`). İki rakam arasındaki yatay bağlantı çizgisi tek başına kırpılırsa `6`'ya çok benzer.
- **Nasıl ayırt edilir?**
  1. **Grup içi sıra testi (Kesin Kural):** Bir üçlü grupta yalnızca **tek bir BİRLER (1–9)** rakamı bulunabilir ve yeri `YÜZLER` ile `ONLAR` arasıdır (`YÜZ → BİR → ON`). Eğer grupta zaten `2, 3, 4, 5, 7, 8, 9` gibi bir birlik okuduysanız, onun yanındaki kısa yatay çizgi **kesinlikle `6` olamaz**; bağlantı çizgisidir!
  2. **Kalem basıncı ve konum:** Gerçek `6`, kendi başına belirgin bir kalem basışıyla (çoğu zaman hafif sağdan sola kalınlaşarak veya küçük bir baş/kuyruk darbesiyle) yazılır; bağlantı çizgisi ise bir önceki harfin çıkış ucundan bir sonrakinin giriş ucuna kesintisiz uzanır.

### Tuzak 2: Dikey çıkış/iniş çizgisini `1` (`vâhid`) sanmak
- **Neden olur?** `1` (`1.png`) yukarıdan aşağıya dikey/hafif eğik bir `elif` çizgisidir. `100` (`mie`), `4` (`erbaa`), `7` (`seb'a`), `8` (`semâniye`), `9` (`tis'a`), `70` (`seb'ûn`) ve `1000` (`elf`) işaretlerinin içinde de dikey direkler vardır.
- **Nasıl ayırt edilir?**
  1. Dikey çizgi alttan bir çanağa veya halkaya bağlanıyorsa önce `100`, `8`, `70`, `80`, `90`, `1000` veya `10000–90000` bütününün parçası olup olmadığına bakın.
  2. Grup içi sırada `ONLAR`dan **sonra** (yani solunda) tek başına `1` gelemez! Örneğin `20`'nin solunda görünen dikey çizgi `1` değil, ya yeni bir grubun başlangıcıdır ya da `elf` (`1000`) çarpanının direğidir.

### Tuzak 3: İki parçalı tek bir işareti iki ayrı rakam sanmak
Bazı siyakat işaretleri müstakil hâlde bile iki alt bileşenden oluşur:
- **`20` (`20.png`):** Sağda küçük `ع` başı + solda uzun yatay `ـح` çanağı vardır. Sağdaki başı `10` (`ء`), soldaki çanağı `60` (`ح`) diye **iki ayrı onlar rakamı** okumayın! Bir grupta iki tane ONLAR rakamı (`10 + 60`) **bulunamaz**; böyle bir okuma çıktığında doğru işaret `20`'dir.
- **`20.000` (`20000.png`):** Sağda küçük `ء/ع` başı + solda çift dişli `elf` çanağı vardır. Bunu `10 + 60.000` diye ayırmayın (`10 + 60000` kanonik olarak imkânsızdır; ikisi de onlar basamağıdır). Doğrusu tek işaret olan `20000`'dir.
- **`100.000` – `900.000`:** Sağda yüzlük (`100`..`900`), solda `elf` (`1000`) durur. Algoritmada `100 + 1000` yalnız başına gelmez (101 bin istisnası olan `100 + 1 + 1000` hariç); yüzlüğün hemen ardındaki `elf` onunla birleşik **`Yüz Bin` (`100000`..`900000`)** işaretidir.

### Tuzak 4: Bitişik iki işareti tek bir işaret sanmak
- Örneğin arşivde `100 + 5` (`105`) bitişik yazıldığında `100`'ün alt halkası `5`'in üçgen/halka gövdesine bir çizgiyle bağlanır ve ilk bakışta `500` veya `900` gibi görünebilir.
- **Ayırt etme ipucu:** `500` (`500.png`) ve `900` (`900.png`) işaretlerinde yüzlük (`mie`) halkası **solda/ortada** tek bir bütünleşik düğüm oluşturur; `100 + 5` bitişiğinde ise sağda tam bir `100` (`ما`) dikmesi ve halkası, onun solunda ayrı bir `5` (`ه/د`) gözü seçilir.

### Tuzak 5: `101.000, 201.000 … 901.000` özel yapısını kaçırmak
- Uygulamanın algoritmasında `101.000` sayısı `100 + 1000` **değildir** (çünkü `100 + elf` = `100.000` olur!).
- Kâtip bunu `100 + 1 + 1000` (`mie + vâhid + elf`) olarak yazar ve çoğu zaman `1` ile `1000`'i alttan ince bir çizgiyle bitiştirir. Ortadaki `1` dikmesini atlamayın.

### Tuzak 6: Yazım Eğikliğinde `2` (*isnân*) ile `8` (*semâniye*) Karışıklığı
Arşiv belgelerinde hızlı ve eğik yazılan **`2`** (*isnân*), iki dikey kolu yukarı uzayıp daraldığında ilk bakışta **`8`** (*semâniye*) gibi görünebilir (gerçek arşiv örneği: `340.532` sayısındaki `2`).
- **Ayırt etme kuralı:** Standart **`8`** (`لل`) işaretinin **sol alt tabanında sola doğru uzanan belirgin bir yatay kuyruk (`ـلل`)** bulunur. Eğik yazılmış **`2`** ise kolları uzasa bile **sola taşan alt kuyruğu olmayan** kapalı tabanlı bir `U/V` çanağıdır.
- **Kesin sağlama:** Muhasebe kaydında `minhâ + el-bâkî = ana sayı` (yekûn) toplamında birler basamağında `6` fark (`8 - 2 = 6`) çıkıyorsa hemen `2 ↔ 8` kontrolü yapın.

### Tuzak 7: Yazım Eğikliğinde ve Sıkışık Satırda `60` (*sittûn*) ile `80` (*semânûn*) Karışıklığı
Uygulamada **`60`** (`60.png`) yüksek ve geniş bir `ح` harfi görünümündedir. Ancak gerçek arşiv belgelerinde (özellikle keşîde çizgisi altında sıkışık veya eğik yazıldığında) `60`'ın gövdesi dikey olarak basılır ve sağa uzanan alt kolu kısalır; bu hâliyle **`80`** (*semânûn*) işaretine çok benzer (gerçek arşiv örnekleri: `335.765` ve `4.767` sayılarındaki `60`).
- **Ayırt etme kuralı:** Kısa/eğik arşiv **`60`** işaretinde **üst-sol yatay çizgi sola doğru belirgin biçimde uzun** çıkar ve keskin bir köşeyle aşağı-sağa kırılır (`ح` başı korunur). **`80`** (*semânûn*) ise üst-sol çıkıntısı çok kısa, gövdesi daha dik ve yuvarlak bir `U` çanağıdır.
- **Kesin sağlama:** Yekûn sağlamasında onlar basamağında `20` veya `40` fark (`80 - 60 = 20`) görülüyorsa `60 ↔ 80` eğik yazım varyantını mutlaka sınayın.

![Arşivde Yazım Eğikliği Varyantları: 2 ↔ 8 ve 60 ↔ 80](../assets/tablo/egik-yazim-varyantlari.png)
*(Tekil kesitler: `assets/arsiv-varyantlari/2_arsiv_egik.png`, `60_arsiv_kisa_1.png`, `60_arsiv_kisa_2.png`)*

---

## 4. Adım Adım Bölütleme (Segmentasyon) Algoritması

Bir arşiv görüntüsündeki bitişik siyakat dizisini çözerken şu 5 adımı sırasıyla uygulayın:

1. **Sınır ve Yön Tespiti:** Sayı bloğunun en sağ başlangıcını ve en sol bitiş kuyruğunu bulun. Okumaya daima **en sağdan** başlayın.
2. **Çarpan Çapalarını (`Anchor`) İşaretleyin:** Zincirin içinde en kolay seçilen büyük yapı taşlarını önce tespit edin:
   - Ortada veya solda **`merre mie elf`** (`مـره مائه الف` — yüksek dikey direkli `ط/ما` ve solda `الف` çanağı) var mı? Varsa zinciri iki ana kesime böler: sağ taraf `× 100.000`, sol taraf kalan (`< 100.000`).
   - **`elf` (`1000` ve bin formları `3000..900000`)** kuyrukları nerede? Her bin formu bir "binler grubu"nun **son (en sol)** sınırını kapatır! Ondan sonra (daha solda) gelen temel işaretler artık birler–yüzler (`< 1000`) grubuna aittir.
3. **İskelet Üzerinde Boğum / Köprü Analizi:** Her alt kesimde kalemin kalın gövde çizgileri (asıl harf/rakam gövdeleri) ile iki gövde arasındaki **ince yatay/eğik geçiş köprülerini** birbirinden ayırın. Kesim noktalarını bu ince köprülerin ortasına koyun.
4. **Sıra Grameriyle Doğrulama (`YÜZ → BİR → ON`):**
   Ayırdığınız her üçlü grup adayının sırasını kontrol edin:
   - Geçerli kalıplar: `[YÜZ]`, `[BİR]`, `[ON]`, `[YÜZ + BİR]`, `[YÜZ + ON]`, `[BİR + ON]`, `[YÜZ + BİR + ON]`.
   - Geçersiz kalıp çıktıysa (ör. `[YÜZ + ON + BİR]`, `[BİR + BİR]`, `[ON + ON]`) bölütleme sınırınız yanlıştır; ya bir bağlantı çizgisini rakam saydınız ya da iki parçalı tek bir rakamı (ör. `20`) ikiye böldünüz.
5. **`scripts/siyakat.py coz` ile Kanonik Denetim:**
   Elde ettiğiniz diziyi çözümleyiciye verin:
   ```bash
   python scripts/siyakat.py coz "100 5 20000 100 5 20"
   ```
   `kanonik_mi: true` ve `uyarilar: []` dönüyorsa bölütleme siyakat gramerine tam uygundur. Uyarı dönüyorsa alternatif bölütlemeyi deneyin ve belgedeki **yekûn (toplam)** satırıyla sağlamasını yapın.
