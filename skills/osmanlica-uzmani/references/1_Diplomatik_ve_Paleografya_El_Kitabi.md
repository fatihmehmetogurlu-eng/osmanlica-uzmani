# Osmanlı Türkçesi, Paleografya ve Diplomatik El Kitabı

Bu başvuru el kitabı; Osmanlıca imlâ (ortografi), Arapça/Farsça gramer kalıpları, paleografya (Rik‘a, Divânî, Siyâkat, Ta‘lîk, Nesih, Matbu), diplomatika (Ferman, Berat, Buyruldu, Arzuhal, Telhis, İrâde, Mühimme, Şer‘iyye Sicili, Hüccet, Fetva, Vakfiye, Kitâbe) ve arşiv belge türleri için hızlı okuma kurallarını içerir.

---

## 1. Yerel Bilgi Bankası ve Sorgulama Araçları (Zorunlu İlk Adım)

Osmanlıca bir kelime, imlâ (Arap harfli yazılış), tarihî yer adı, diplomatik terim veya arşiv belgesi sorulduğunda **ezberden tahmin yürütmek yerine** yerel MCP araçlarını (`bilgi_bankasi_ara`, `rasm_ara`, `yer_adi_ara`, `ibare_ara`, `olcu_sikke_fon_ara`, `siyakat_coz`, `takvim_cevir`, `metin_dogrula`) veya CLI'da `${OSMANLICA_HOME}/osmanlica_sorgula.py` aracını çalıştırarak açık bilgi bankasını (`osmanlica_public_kb.db`) sorgula:

```bash
# 1. Kelime anlamı ve Osmanlıca imlâsı (Latin veya Osmanlıca harflerle arama):
python3 ${OSMANLICA_HOME}/osmanlica_sorgula.py -k "mübâşeret"
python3 ${OSMANLICA_HOME}/osmanlica_sorgula.py -k "مباشرت"

# 2. Tarihî Osmanlı Yer Adları:
python3 ${OSMANLICA_HOME}/osmanlica_sorgula.py -y "Turgudlu"
python3 ${OSMANLICA_HOME}/osmanlica_sorgula.py -y "طورغودلى"

# 3. Ricâl ve Hükümdar Kronolojisi:
python3 ${OSMANLICA_HOME}/osmanlica_sorgula.py -r "Petro" --devlet Rusya

# 4. Diplomatik Kalıplar ve Siyâkat Araması:
python3 ${OSMANLICA_HOME}/osmanlica_sorgula.py -b "buyruldu"
```

---

## 2. Osmanlı Türkçesi İmlâ (Ortografi) Kuralları

### A. Okutucu Harfler (Hurûf-ı İmlâ)
1. **Elif (`ا` / `آ`):**
   - Kelime başında `آ` (medli elif) kalın **a** veya uzun **â** okutur (`آدم` = âdem, `آتش` = ateş, `آل` = al).
   - Kelime başında normal `ا` ince **e** (veya kendinden sonraki `و` / `ی` ile birlikte ünlü) okutur (`ال` = el, `اول` = ol/öl/ul/ül, `ايل` = il/el).
   - Kelime ortasında ve sonunda kendinden önceki harfi **a** (nadir Türkçe kelimelerde e) okutur (`طاش` = taş, `باش` = baş, `پاشا` = paşa).
2. **He (`ه` / `ـه`):**
   - Kelime ortasında ve sonunda **a / e** okutucusudur (`ده ده` = dede, `قره` = kara, `كيجه` = gece). **Kendinden sonraki harfe ASLA bitişmez!** (Kelime ortasında kendinden sonraya bitişen `ـهـ` okutucu değil, ünsüz `h` sesidir).
3. **Vav (`و`):**
   - Türkçe kelimelerde yuvarlak ünlüleri (**o, ö, u, ü**) okutur (`قوش` = kuş, `كوز` = göz, `يول` = yol, `سوز` = söz).
   - Arapça ve Farsça kelimelerde uzun **û / ô** veya ünsüz **v** sesini verir (`مكتوب` = mektûb).
4. **Ye (`ی`):**
   - Türkçe kelimelerde **ı, i** okutucusudur (`قيز` = kız, `ديل` = dil, `سورى` = sürü).
   - Arapça/Farsça kelimelerde uzun **î**, nispet î'si (`عثمانى` = Osmânî) veya **y** ünsüzüdür.

### B. Türkçe Kelimelerde Kalınlık-İncelik Eşleşmesi
Türkçe kökenli kelimelerde ünlü uyumu, seçilen ünsüz harfle gösterilir:
| Ses | Kalın Ünlülerle (`a, ı, o, u`) | İnce Ünlülerle (`e, i, ö, ü`) | Örnekler |
| :--- | :--- | :--- | :--- |
| **T / D** | **ط** (`طاش` taş, `طاغ` dağ, `طورمق` durmak) | **ت / د** (`تپه` tepe, `ديل` dil) | Başta `ط` hem *t* hem *d* okunabilir (`طوقوز` dokuz). |
| **S** | **ص** (`صو` su, `صاری` sarı, `صول` sol) | **س** (`سوز` söz, `سوت` süt, `سس` ses) | `ص` Türkçe kelimede daima kalın *s* bildirir. |
| **K** | **ق** (`قره` kara, `قوش` kuş, `قير` kır) | **ك** (`كوز` göz, `كول` göl, `كيجه` gece) | |
| **G / Ğ** | **غ** (`آغاج` ağaç, `طاغ` dağ, `ياغمور` yağmur) | **ك / گ** (`كوك` gök, `دكرمك` değmek) | |

### C. Kef (`ك`) Harfinin 4 Fonetik Değeri
Matbu ve el yazısında çoğu zaman tek şekilde (`ك` / `ک`) yazılan harf bağlama göre 4 ses verir:
1. **Kâf-ı Arabî (`ك`):** İnce **k** (`كلام` kelâm, `كميك` kemik).
2. **Kâf-ı Fârisî / Gef (`گ`):** İnce **g** (`گل` gül, `گون` gün, `كوزل` güzel).
3. **Kâf-ı Yâyî (`ك`):** İnce **ğ / y** (`دكل` değil, `اكر` eğer, `بك` bey).
4. **Kâf-ı Nûnî / Sağır Kef (`ڭ`):** Damaksı **ñ (n)** sesi. Özellikle tamlayan eki (`-in/-un` -> `نك / ڭ`), 2. şahıs iyelik ve fiil ekleri (`-n, -nız` -> `ك / كز`) ve köklerde (`دڭز` deniz, `صوڭره` sonra, `بيڭ` bin, `بڭا` bana, `سڭا` sana, `اوڭا` ona, `يكى` yeni, `كوكول` gönül) kullanılır.

### D. Kalıplaşmış Türkçe Eklerin İmlâsı (Klişe İmlâlar)
Türkçe ekler ses uyumuna göre değişse de yazılışları **sabit (klişe)** kalır:
- **Çokluk eki (`-lar/-ler`):** Daima **`لر`** (`آدملر` adamlar, `اولر` evler).
- **Bulunma eki (`-da/-de/-ta/-te`):** Daima **`ده`** (`يولده` yolda, `اوده` evde, `باشده` başta).
- **Ayrılma eki (`-dan/-den/-tan/-ten`):** Daima **`دن`** (`يولدن` yoldan, `اودن` evden).
- **İlgi / Tamlayan eki (`-ın/-in/-un/-ün`, `-nın/-nin`):** Ünsüzden sonra **`ك` (`ڭ`)**, ünlüden sonra **`نك` (`نڭ`)** (`بابانك` babanın, `اوك` evin).
- **Belirtme (Yükleme) eki (`-ı/-i/-u/-ü`, `-yı/-yi`):** Daima **`ى` / `يى`** (`اوى` evi, `قپويى` kapıyı — yuvarlak ünlüde bile `و` değil `ى` yazılır!).
- **Yönelme eki (`-a/-e`, `-ya/-ye`):** Daima **`ه` / `يه`** (`اوه` eve, `قپويه` kapıya).
- **Vasıta / İle eki (`-la/-le`):** **`له` / `يله`** (`اليله` eliyle).
- **Bildirme eki (`-dır/-dir/-dur/-dür`):** Daima **`در`** (`كوزلدر` güzeldir, `يوقدر` yoktur).
- **Mastar eki (`-mak/-mek`):** Kalında **`مق`** (`اولمق` olmak), incede **`مك`** (`كلمك` gelmek).
- **Görülen geçmiş zaman (`-dı/-di/-du/-dü`):** Daima **`دى`** (`كلدى` geldi, `اولدى` oldu — 3. şahısta `و` yazılmaz!).
- **Öğrenilen geçmiş zaman (`-mış/-miş/-muş/-müş`):** Daima **`مش`** (`كلمش` gelmiş, `اولمش` olmuş).
- **Şimdiki zaman (`-ıyor/-iyor/-uyor/-üyor`):** **`يور` / `ايور`** (`كليور` geliyor).
- **Zarf-fiil (`-ıp/-ip/-up/-üp`):** Daima **`وب` / `يوب`** (`كلوب` gelip, `اولوب` olup, `اوقويوب` okuyup).

---

## 3. Arapça ve Farsça Gramer Kalıpları

### A. Arapça Kelime Yapısı (Sülâsî ve Mezîdünfîh Bâblar)
Arapça kelimeler 3 aslî harfli (**fa-a-le: ف ع ل**) kökten vezinlerle (kalıplarla) türetilir. Zâid (ekleme) harfler **`سألتمنيها` (Elif, Sin, Te, Mim, Nun, Ye, He, Vav)** harfleridir.

| Bâb Adı | Mastar Vezni | İsm-i Fâil | İsm-i Mef'ûl | Örnekler (Mastar / Fâil / Mef'ûl) |
| :--- | :--- | :--- | :--- | :--- |
| **Sülâsî Mücerred** | Semâî (`فَعْل، فُعُول، فِعالَة`) | **فَاعِل** (`kâtib`) | **مَفْعُول** (`mektûb`) | `علم` (ilm), `عالم` (âlim), `معلوم` (ma'lûm) |
| **1. İf'âl (إفْعال)** | `إفْعال` | **مُفْعِل** (`müf'il`) | **مُفْعَل** (`müf'al`) | `إخراج` (ihrâc), `مخرج` (muhric), `مكرم` (mükrem) |
| **2. Tef'îl (تَفْعِيل)** | `تَفْعِيل / تَفْعِلَة` | **مُفَعِّل** (`müfa''il`) | **مُفَعَّل** (`müfa''al`) | `تعليم` (ta'lîm), `معلم` (muallim), `مرتب` (müretteb) |
| **3. Müfâ'ale (مُفَاعَلَة)**| `مُفَاعَلَة / فِعَال` | **مُفَاعِل** (`müfâ'il`) | **مُفَاعَل** (`müfâ'al`) | `مكاتبه` (mükâtebe), `مخاطب` (muhâtab), `مبارك` (mübârek) |
| **4. İnfi'âl (إنْفِعال)** | `إنْفِعال` | **مُنْفَعِل** (`münfa'il`)| *(Lazım/Edilgen)* | `انكسار` (inkisâr), `منكسر` (münkesir) |
| **5. İfti'âl (إفْتِعال)** | `إفْتِعال` | **مُفْتَعِل** (`müfte'il`)| **مُفْتَعَل** (`müfte'al`)| `احترام` (ihtirâm), `محترم` (muhterem), `مشترك` (müşterek) |
| **6. Tefa''ul (تَفَعُّل)** | `تَفَعُّل` | **مُتَفَعِّل** (`mütefa''il`)| **مُتَفَعَّل** | `تشكّر` (teşekkür), `متشكّر` (müteşekkir) |
| **7. Tefâ'ul (تَفَاعُل)** | `تَفَاعُل` | **مُتَفَاعِل** (`mütefâ'il`)| **مُتَفَاعَل** | `تجاوز` (tecâvüz), `متساوى` (mütesâvî) |
| **8. İf'ilâl (إفْعِلال)** | `إفْعِلال` | **مُفْعَلّ** (`müf'all`) | — | `احمرار` (ihmirâr - kızarma), `مغبر` (muğber) |
| **9. İstif'âl (إسْتِفْعال)**| `إسْتِفْعال` | **مُسْتَفْعِل** (`müstef'il`)| **مُسْتَفْعَل** (`müstef'al`)| `استغفار` (istiğfâr), `مستقبل` (müstakbel), `مستخدم` (müstahdem) |

### B. Farsça İzafet (Tamlama) Kuralları
Tamlanan (1. kelime) başta, tamlayan/sıfat (2. kelime) sonda yer alır:
1. **Ünsüzle biten kelimelerde (`-i / -ı`):** `دولتِ عليه` (*Devlet-i Aliyye*), `خطِ همايون` (*Hatt-ı Hümâyûn*).
2. **Güzel He (`ه`) veya Ye (`ى`) ile bitenlerde (`-i / -î` — Hemze-i izafet `ء`):** `خزينهٔ عامره` (*Hazîne-i Âmire*), `مكتوبىٔ صدر عالى` (*Mektûbî-i Sadr-ı Âlî*).
3. **Elif (`ا`) veya Vav (`و`) ile bitenlerde (`-yı / -yi` — Yâ-yı izafet `ى`):** `شوراى دولت` (*Şûrâ-yı Devlet*), `آرزوى دل` (*Ârzû-yı dil*).

---

## 4. Osmanlı Paleografyası, Diplomatik ve Siyâkat Rehberi Metodolojisi

### A. Siyâkat Rehberi (@ZAFERSIK) Arşiv Okuma Metodolojisi ve Hat İpuçları
1. **Kalıp İbarelerle Çerçeveyi Kur:** Arşiv belgelerinin başı (Hitap/Elkab) ve sonu (Dua/Hatime/Tarih) standart diplomatik kalıplardan oluşur. Önce bu kalıpları çözerek kâtibin el alışkanlığını (harf karakterini) tanı.
2. **Rika ve Divânî Kırmasında Harf Değişimleri:**
   - **Sin (`س`) ve Şın (`ش`):** Dişler düzleşir; `ش` harfinin üç noktası kelimenin sonunda kuyruk kıvrımına (`ـش`) dönüşür.
   - **Kef (`ك`) ve Lam (`ل`):** Kelime sonunda `ك` ve `ل` çanakları ile `ن` noktası birleşik kuyruk yapabilir.
   - **Be-Re (`بر`), Be-Ye (`بى`), Mim-He (`مه`):** Harfler üst üste (istifli) biner (`اولوب` kelimesinde `و-ل-و-ب` tek akışta yazılır).
   - **Mim (`م`):** Gözü kapanır, aşağı doğru küçük bir kademe yapar.
   - **Dal (`د`) ve Ra (`ر`):** Rika'da `د` yukarıdan kırılırken `ر` düz kavisle iner; Divânî'de `ر` ve `ز` sola yukarı doğru kıvrılır.
   - **Kâf/Gayın/Fe/Kaf Noktaları:** İki nokta düz çizgiye (`ـ`), üç nokta şapkaya (`^`) dönüşür.
3. **Siyâkat Yazısı:**
   - Maliye, tapu tahrir, rûznâmçe ve muhasebe kayıtlarında kullanılır; noktalar çoğunlukla konulmaz, harfler dikey ve köşeli/kuyrukludur (`منه`, `يكون`, `حاصل`, `عن`, `فى`, `حمن` = Hazine-i Amire/el-مؤمنين).
   - **Erkâm-ı Dîvâniyye (Siyâkat Rakamları):** Arapça sayı adlarının (`احد، اثنان، ثلثه، اربعه، خمسه، سته، سبعه، ثمانيه، تسعه، عشره، مائه، الف`) stilize ve kısaltılmış halleridir.

### B. Arabî (Hicrî) Aylar ve Arşiv Kısaltmaları (Rumuzları)
Arşiv belgelerinin tarih rüknünde aylar çoğunlukla **tek veya iki harfli rumuzlarla** yazılır:
| Sıra | Ay Adı | Osmanlıca Yazılışı | Arşiv Rumuzu (Kısaltması) | Latin Transkripsiyon Gösterimi |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Muharrem** | محرم | **م** | **M.** |
| 2 | **Safer** | صفر | **ص** | **S.** |
| 3 | **Rebîülevvel** | ربيع الاول | **را** | **Ra. / R.Evvel** |
| 4 | **Rebîülâhir** | ربيع الآخر | **ر** | **R.** |
| 5 | **Cemâziyelevvel**| جماذى الاولى | **جا** | **Ca.** |
| 6 | **Cemâziyelâhir**| جماذى الآخره | **ج** | **C.** |
| 7 | **Receb** | رجب | **ب** | **B.** |
| 8 | **Şa'bân** | شعبان | **ش** | **Ş.** |
| 9 | **Ramazân** | رمضان | **ن** | **N.** |
| 10 | **Şevvâl** | شوال | **ل** | **L.** |
| 11 | **Zîlkade** | ذى القعده | **ذا** | **Za.** |
| 12 | **Zîlhicce** | ذى الحجه | **ذ** | **Z.** |

- **Gün Tabirleri:**
  - **`غره` (Gurre):** Ayın 1. günü (`Gurre-i N.` = 1 Ramazan).
  - **`سلخ` (Selh):** Ayın son (29 veya 30.) günü.
  - **`اوائل` (Evâil):** Ayın ilk 10 günü (1–10).
  - **`اواسط` (Evâsıt):** Ayın orta 10 günü (11–20).
  - **`اواخر` (Evâhir):** Ayın son 10 günü (21–30).
  - **`فى` (Fî):** "... tarihinde / gününde" (`Fî 19 Ra. sene [1]187` — bin basamağı olan `1` çoğu zaman düşürülür!).

### C. Belge Türlerine Göre Klasik Kalıp İbareler (Diplomatik Rükünler)
1. **Arzuhal / İstida / Tezkire:**
   - **Davet:** `هو` (*Hû*) veya `بسمه تعالى`
   - **Hitap (Elkab):**
     - Sadrazama: `حضور سامىٔ حضرت صدارتپناهى يه` (*Huzûr-ı sâmî-i hazret-i sadâret-penâhîye*) veya `دولتلو عنايتلو ابهتلو فخامتلو سلطانم حضرتلرى صاغ اولسون`
     - Nezaret/Valiliğe: `... نظارت / ولايت جليله سى جانب عاليسنه`
   - **Nakil Başlangıcı:** `معروض چاكر كمينه لريدر كه` (*Ma'rûz-ı çâker-i kemîneleridir ki*) veya `عرض بنده لريدر كه` (*Arz-ı bendeleridir ki*) veya `داعيلريدر كه` (İlmiye mensubu ise).
   - **Hatime (Dua):** `اول بابده و هر حالده امر و فرمان حضرت من له الامرندر` (*Ol bâbda ve her hâlde emr ü fermân hazret-i men lehü'l-emrindir*) veya `امر و فرمان حضرت ولي الامرندر`.
   - **İmza:** `بنده` (*Bende* - Kul) veya `الداعى` (*Ed-dâ'î* - Dua eden).

2. **Buyruldu ve Derkenar Kalıpları:**
   - `صح` (*Sahh* - Doğrudur/İncelendi, buyruldu üstünde yer alır).
   - `شرف يافتهٔ صدور اولان خط همايون شوكت مقرون موجبنجه...` (*Şeref-yâfte-i sudûr olan hatt-ı hümâyûn-ı şevket-makrûn mûcebince...*)
   - `ديوان همايوندن / باش محاسبه يه قيد و صورت ويريلمك ديو بويرلدى` (*... kayd ve sûret verilmek deyü buyruldu*).

3. **Ferman / Berat / Hüküm (Mühimme & Ahkâm):**
   - **Tuğra:** Padişahın tuğrası.
   - **Elkab & Dua:** `... قاضيسنه حكم كه` (*... kâdîsına hüküm ki*), `قدوة القضاة و الحكام معدن الفضل و الكلام مولانا... زيد فضله` (*Kıdvetü'l-kudât ve'l-hükkâm ma'denü'l-fazl ve'l-kelâm Mevlânâ... zîde fazluhû*).
   - **Nakil:** `توقيع رفيع همايون واصل اوليجاق معلوم اولا كه` (*Tevkî'-i refî'-i hümâyûn vâsıl olıcak ma'lûm ola ki*).
   - **Emir:** `بويردم كه حكم شريفمله...` (*Buyurdum ki hükm-i şerîfimle...*).
   - **Te'kid:** `شويله بيله سن علامت شريفه اعتماد قيله سن` (*Şöyle bilesin alâmet-i şerîfeye i'timâd kılasın*).
   - **Tarih ve Mahall-i Tahrir:** `تحريراً فى اواسط شهر... سنه... بمقام قسطنطينيه المحروسه` (*Tahrîren fî evâsıt-ı şehr-i...bi-makâm-ı Kostantiniyyeti'l-mahrûse*).

---

## 5. Görsel Belge / Metin Okuma İş Akışı

Kullanıcı bir Osmanlıca belge görseli (PNG/JPG/WEBP/PDF) paylaştığında veya bir metni okumanı/yazmanı istediğinde `SKILL.md` içindeki 11 aşamalı akışı izle:
1. Görüntüyü `belge_hazirla` ve `satir_bol` MCP araçlarıyla ön-işleyip satır satır incele (şüpheli bölgelerde `bolge_yakinlastir` kullan).
2. Belgenin **türünü** (Arzuhal, Buyruldu, Ferman, Berat, İrade, Mühimme, Şer'iyye Sicili, Hüccet, Mektup, Kitabe, Matbu metin) ve **hattını** (Rik‘a, Divânî, Siyâkat, Ta‘lîk, Nesih/Matbu) tespit et.
3. Tereddüt ettiğin her kelimeyi, tamlamayı, tarihi veya yer adını MCP araçlarıyla (`rasm_ara`, `bilgi_bankasi_ara`, `yer_adi_ara`, `ibare_ara`, `takvim_cevir`, `metin_dogrula`) veya `osmanlica_sorgula.py` ile doğrula. Okunamayan yerleri `[okunamadı]`, şüpheli yerleri `kelime [alternatif: ...]` olarak işaretle.
4. Çıktıyı varsayılan olarak **`SKILL.md` 3 ana bölüm** halinde sun (*1. Akademik Transkripsiyon*, *2. Günümüz Türkçesine Sadeleştirme*, *3. Diplomatik ve Tarihsel Notlar*). Kapsamlı rapor istendiğinde `transkripsiyon_ve_paleografya_kilavuzu.md` içindeki **Genişletilmiş 6 Bölümlü Akademik Rapor** alt başlıklarını 3. bölüm altında aç.

---

## Arşiv Belge Türleri Hızlı Okuma Şablonları

- **Arz-ı Hâl / İstida (Rik'a):** `Hû` → Hitap (`Huzûr-ı Âlî...`) → `Ma'rûz-ı çâker-i kemîneleridir ki` → Talep → `ol bâbda emr ü fermân...` → İmza/mühür.
- **Temessük / Hüccet (Ta'lîk / Rik'a):** `Bâis-i nemîka budur ki` / `Sebeb-i tahrîr-i hurûf oldur ki` → Hudut (`bir taraftan...`) → Tasarruf/bedel → Tarih → `Şühûdü'l-hâl`.
- **Evlenme İzni / İzinnâme:** Kadı hitabı → Gelin/damat künyesi → `mâni'-i şer'îsi yoğise` → `mehr-i müeccel/muaccel` → Vekiller ve şahitler → Akd tarihi.
- **Nüfus Tezkeresi / Tapu Senedi:** Matbu tablo alanlarını önce başlık satırlarıyla eşleştir, el yazısı sütunları satır satır oku.
- **Berat-ı Âlîşân (Divânî):** Tuğra → `Nişân-ı şerîf` → Tevcih/cihet/vakıf şartı → `alâmet-i şerîfeme i'timâd kılalar` → `tahrîren fî...`.
- **Ferman & Hatt-ı Hümâyûn:** Beyaz üzerine hatt-ı hümâyûn ile telhis/arz üzeri onay (`Manzûrum olmuştur`, `Mûcebince...`) ve kalem derkenarlarını ayrı bölgeler olarak etiketle.
- **Vakfiye & Kadı Sicili:** `mahfil-i kazâda`, `vakf-ı mezbûr`, `ikrâr ve i'tirâf`, `gıbbe's-süâl`, `şühûdü'l-hâl`.
