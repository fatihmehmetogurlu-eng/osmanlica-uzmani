# Gemini ile Osmanlıca Uzmanı kurulumu

[English guide](INSTALL_GEMINI.en.md)

## Platformlar ve kapsam

| İstemci | Kurulum |
| --- | --- |
| Gemini CLI — macOS, Windows, Linux (ARM64/Raspberry Pi dahil) | `--client gemini` ile otomatik MCP + skill yapılandırması |
| Gemini for Mac — Görev (Task) modu | Aşağıdaki yerel MCP bağlantısı; MacBook Apple Silicon üzerinde gerçek `rasm_ara` çağrısıyla doğrulandı |
| Gemini for Windows masaüstü | Yerel MCP desteği bu uygulamada doğrulanmadı; Windows'ta Gemini CLI kullanın |
| Linux / Raspberry Pi | Gemini CLI; resmi native Gemini masaüstü uygulaması doğrulanmadı |
| Gemini web ve mobil | Bu yerel stdio kurulumu doğrudan bağlanmaz; ayrı, yetkilendirilmiş uzak MCP bağlantısı gerekir |

CLI ve masaüstü uygulaması farklı istemcilerdir. Yerel bilgi bankası ve 17 MCP aracı ortak olmakla birlikte masaüstü uygulamasının bağlayıcı ayarları CLI ile otomatik eşitlenmez.

## 1. Gemini CLI (macOS, Linux, Raspberry Pi)

Python 3.9+, Git ve [Gemini CLI](https://geminicli.com/docs/get-started/installation/) gerekir. Gemini CLI için desteklenen işletim sistemi ve Node.js sürümünü resmi belgelerden kontrol edin (Node.js 20+). Gemini modeli için ayrıca Google oturumu/ağ bağlantısı gerekebilir; yerel sözlük araçları için ayrı ücretli API anahtarı gerekmez.

```bash
git clone https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani.git
cd osmanlica-uzmani
python3 kurulum.py --client gemini
```

## 2. Gemini CLI (Windows PowerShell)

Python 3.9+, Git ve Gemini CLI kurulu olmalıdır. Python Launcher yoksa `py -3` yerine çalışan `python` komutunu kullanın.

```powershell
git clone https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani.git
Set-Location osmanlica-uzmani
py -3 kurulum.py --client gemini
```

Kurucu, kullanıcı dizininde `.osmanlica-uzmani` altında izole Python ortamını ve doğrulanmış açık veritabanını hazırlar. Windows'ta `.venv/Scripts/python.exe`, macOS/Linux'ta `.venv/bin/python` kullanılır. Yalnızca şu Gemini CLI kayıtlarını yönetir:

- `~/.gemini/settings.json` içindeki `mcpServers.osmanlica-uzmani` (Windows: `%USERPROFILE%\.gemini\settings.json`).
- `~/.gemini/skills/osmanlica-uzmani/` (Windows kullanıcı dizininde eşdeğer yol).

Antigravity'nin `.gemini/config/mcp_config.json` dosyası farklıdır ve değişmez. Diğer MCP sunucuları, kullanıcı ayarları, küresel MCP izin listeleri ve özel manuel kurulumlar korunur; bozuk, yinelenen anahtarlı veya beklenmeyen şemalı JSON üzerine yazılmaz. Kurucu otomatik `trust=true` ayarlamaz. Mevcut aynı isimli manuel kayıt varsa yedekleyin ve ayrı hedef seçin; korumayı otomatik aşmayın.

### Doğrulama

Kurucunun `status=OK`, `smoke_test.ok=true`, 17 araç ve `public_local` profili bildirmesini kontrol edin. Yeni Gemini CLI oturumunda:

```bash
gemini mcp list
gemini
```

Oturumda `/mcp list` ve `/skills list` ile aracı ve beceriyi kontrol edin. Sadece güvendiğiniz proje klasöründe çalışın; Gemini CLI'nin çalışma alanı güveni veya mevcut global MCP izin listesi bağlantıyı kısıtlıyorsa kendi tercihinize göre gözden geçirin. Sırf kurulum için bu korumaları otomatik kapatmayın.

Örnek istek: **Osmanlıca Uzmanı MCP bağlayıcısının rasm_ara aracını query="کتاب", limit=1 ile çağır; ilk sonucu ve kaynağını bildir. Başka araç kullanma.**

Gerçek MCP çağrısı görülmeden yalnızca modelin cevabını başarılı bağlantı kabul etmeyin.

Güncelleme: `python3 kurulum.py --client gemini --update` (Windows: `py -3`).
Kaldırma: `python3 kurulum.py --client gemini --uninstall`. Bu seçenek yalnızca yönetilen Gemini CLI kaydını kaldırır ve diğer yönetilen istemciler ortak çalışma ortamını kullanıyorsa ortamı korur. Elle bağlı masaüstü MCP kayıtları kurucu tarafından sayılmaz; paylaşılan ortamı kullanan masaüstü bağlantısı varsa kaldırmadan önce bunu dikkate alın. `--client all` Gemini CLI'yi de içerir.

## 3. Gemini for Mac (masaüstü uygulaması) — elle bağlama

Çalışır durumda standart kurulumunuz varsa ikinci kez veritabanı indirmeyin. Yoksa yukarıdaki Python kurulumunu kullanın; Gemini CLI uygulamasını başlatmanız gerekmez. CLI ayarı Gemini Mac bağlayıcısını otomatik eklemez.

1. Gemini for Mac'te **Görev (Task)** moduna geçin.
2. **Özelleştir (Customize) → Bağlayıcılar (Connectors) → + Özel (Custom) → Yerel MCP (Local MCP)** bölümünü açın.
3. Ad olarak `osmanlica-uzmani-mcp` veya `osmanlica-uzmani` yazın. Ayrı bir beceri aynı isimdeyse bağlayıcıyı seçtiğinizden emin olun.
4. Komut alanına **mutlak yollarla** şu komutu yazın. Örnekteki `KULLANICI` ve kurulum yolu kendi Mac'inize göre değiştirilmelidir:

```bash
/usr/bin/env OSMANLICA_HOME="/Users/KULLANICI/.osmanlica-uzmani" OSMANLICA_PROFILE=public_local OSMANLICA_PUBLIC_ONLY=1 PYTHONUTF8=1 PYTHONIOENCODING=utf-8 "/Users/KULLANICI/.osmanlica-uzmani/.venv/bin/python" "/Users/KULLANICI/.osmanlica-uzmani/osmanlica_mcp_server.py"
```

İsterseniz Terminal'de önce aynı komutu çalıştırın: stderr'de `mcp_startup` ve `tool_count: 17` görülmeli; sunucunun stdin beklemesi normaldir. Ctrl+C ile kapatın. Kendi kullanıcı adınız ve kurulum yolunuzdan emin olmak için kurucu çıktısındaki `install_home` ve `python_bin` alanlarını kullanın.

5. Başlangıçta **Tam dosya erişimi** kapalı kalsın. Gemini'nin ayarlarına yalnızca gereken kurulum/çalışma klasörünü bağlamayı deneyin. Test edilen Mac sürümünde sınırlı erişimle başlatma başarısız oldu; tam dosya erişimi kullanıcı tarafından açıkça etkinleştirildikten sonra bağlantı ve gerçek `rasm_ara` çağrısı başarılı oldu. Bu seçenek tüm dosya ve klasörlere geniş erişim verebilir. Otomatik açılmaz; riskleri kabul etmiyorsanız Gemini CLI yöntemini kullanın. Özel belge/kimlik bilgilerini istemeden paylaşmayın.
6. **Sonraki (Next) / Bağlan (Connect)** ile bağlantıyı tamamlayın. Görev modunda `@` menüsünden **Bağlayıcılar** altındaki Osmanlıca Uzmanı'nı seçin ve doğrulama isteğini çalıştırın. Araç onayında tek seferlik izin yeterlidir.

Windows masaüstü uygulamasında bu yerel MCP ekranının mevcut olduğu doğrulanmadığından Mac adımlarını Windows'a birebir uygulamayın. Windows ve Linux'ta desteklenen yol Gemini CLI'dır.

## Kaynaklar

- [Gemini CLI MCP sunucuları](https://geminicli.com/docs/tools/mcp-server/)
- [Gemini CLI ayarları](https://geminicli.com/docs/cli/settings/)
- [Gemini CLI becerileri](https://geminicli.com/docs/cli/using-agent-skills/)
- [Gemini masaüstü platformları](https://gemini.google/desktop/)

Yerel araç çağrısı tek başına belge çözümleme doğruluğunu, tüm 17 aracın her istemcideki başarısını veya web/mobil bağlantısını kanıtlamaz.
