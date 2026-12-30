# Masaüstü ChatGPT ile Osmanlıca Uzmanı

Hedef: GitHub deposundan yerel araçları kurmak ve masaüstü ChatGPT sohbetinde kullanmak.
Bu yol, **yerel bilgisayar erişimi ve MCP desteği olan masaüstü ChatGPT** içindir.
Hesap/kurum politikaları yerel erişimi kapatmışsa yalnızca sohbet mesajıyla kurulum yapılamaz.

## 1. ChatGPT'ye kurdurma

Yerel bilgisayar erişimini etkinleştirin ve şu mesajı gönderin:

> https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani deposunu masaüstü ChatGPT için standart kurulumla kur (--client chatgpt). Önce README.md ve bu kurulum rehberini oku. Mevcut dosyalarımı koru, kurulum testlerini çalıştır ve bilgi_bankasi_ara ile ferman sorgusunu doğrula. Araçlar oturumda görünmüyorsa gereken yeniden başlatma adımını bildir; kurulumu doğrulanmış gibi gösterme.

Standart kurulum 17 MCP aracını ve açık bilgi bankasını içerir. Yerel HTR modelleri isteğe bağlıdır; standart kurulum için zorunlu değildir.

## 2. Elle kurulum

Python 3.9+ gerekir. İlk kurulumda bağımlılıklar ve yaklaşık 250 MB sıkıştırılmış bilgi bankası internetten indirilir. Bilgi bankası açıldığında yaklaşık 647 MB olur; bağımlılıklar ve güncelleme yedeği için ek boş alan gerekir.

GitHub'da **Code → Download ZIP** seçin ve ZIP dosyasını açın. Terminali `kurulum.py` bulunan klasörde açın. Git kullanıyorsanız:

```bash
git clone https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani.git
cd osmanlica-uzmani
```

macOS:

```bash
python3 kurulum.py --client chatgpt
```

Windows (PowerShell):

```powershell
py -3 kurulum.py --client chatgpt
```

`chatgpt`, kurucudaki `codex` seçeneğinin masaüstü ChatGPT adıdır. İkisi aynı MCP kaydını ve sahiplik işaretini kullanır; JSON sonuçlarında `client: "codex"` görülmesi normaldir. Ayrıca Codex CLI kurmak gerekmez.

Kurucu:
- `~/.osmanlica-uzmani` altında izole Python ortamı ve bilgi bankasını kurar.
- `~/.codex/skills/osmanlica-uzmani` altına beceriyi koyar.
- `~/.codex/config.toml` içine yerel STDIO MCP sunucusunu ekler.
- Kaynak manifestini, veritabanı SHA-256 değerini ve SQLite bütünlüğünü doğrular.
- 17 aracın temel çağrılarını, CLI ve görüntü/PDF bağımlılıklarını sınar.

Windows'ta `~`, kullanıcı profil klasörüdür. Mevcut özel kurulum koruması hata verirse `--force` ile geçiştirmeyin; önce mevcut kurulumu ve uyarıyı inceleyin.

## 3. ChatGPT'den gerçek doğrulama

1. Masaüstü uygulamasında **Settings → MCP servers** bölümünü açın.
2. `osmanlica-uzmani` sunucusunu bulun, etkin olduğundan emin olun ve **Restart** seçin.
3. Yeni bir sohbet açın. `/mcp` ile bağlantıyı kontrol edin.
4. Şunu isteyin: **“Osmanlıca Uzmanı bilgi_bankasi_ara aracını kullanarak ferman kelimesini ara; dönen sürümü ve sonucu göster.”**
5. İzinli yerel bir klasördeki belgeyle `belge_hazirla` ve `satir_bol` araçlarını çağırın; üretilen görüntüleri inceleyin.

`status: "OK"` ve `smoke_test.ok: true` kurucunun kontrolüdür. ChatGPT sohbetinden gerçek araç çağrısı da başarılı olmadan uçtan uca bağlantı doğrulanmış sayılmaz. Temel testlerin geçmesi HTR modellerinin indirildiğini veya tarihî belge okuma doğruluğunun ölçüldüğünü göstermez.

MCP menüsü ya da yerel erişim seçeneği yoksa uygulama sürümünü ve hesabın/kurumun izinlerini kontrol edin. Sohbete yalnızca `SKILL.md` yüklemek Python araçlarını veya bilgi bankasını kurmaz.

## 4. Güncelleme ve kaldırma

GitHub'dan yeni sürümü indirdikten sonra aynı dizinde:

```bash
python3 kurulum.py --client chatgpt --update
```

Güncellemeden sonra MCP sunucusunu yeniden başlatın. Kaldırmak için:

```bash
python3 kurulum.py --client chatgpt --uninstall
```

Windows'ta bu komutlarda `python3` yerine `py -3` kullanın. ChatGPT ve Codex aynı kurulumu paylaştığından kaldırma her ikisinin bu sunucuya erişimini kaldırır.

## ChatGPT web ayrı bir ortamdır

Tarayıcıdaki sohbet yerel STDIO sürecine bu kurulumla doğrudan bağlanmaz. Uzak HTTPS MCP veya desteklenen Secure MCP Tunnel bağlantısı ve ilgili hesap izinleri gerekir. Bu depo hazır bir web MCP hizmeti ya da tünel kurucusu sağlamaz. Talimatları/kılavuzları bir Project'e yüklemek yalnızca metodolojiyi sağlar, 17 yerel aracı etkinleştirmez.

## Resmî kaynaklar

30 Aralık 2026 tarihinde kontrol edildi:
- [OpenAI: MCP — masaüstü STDIO ve ortak config.toml](https://learn.chatgpt.com/docs/extend/mcp)
- [OpenAI: ChatGPT özel MCP bağlantıları ve izinleri](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
