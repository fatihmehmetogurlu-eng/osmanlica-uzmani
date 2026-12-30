# Kurulum yapan ajanlar için

Kullanıcı GitHub bağlantısını verip kurulum istediğinde önce `README.md` dosyasını okuyun.

## Masaüstü ChatGPT

- Yerel bilgisayar erişimi olan masaüstü ChatGPT için `docs/KURULUM_CHATGPT.md` yolunu izleyin ve `python3 kurulum.py --client chatgpt` çalıştırın. Windows'ta `py -3` kullanın.
- Kurucunun varsayılanı Antigravity olduğundan `--client` seçeneğini atlamayın. Codex istemcisinde `--client codex`, Claude Code'da `--client claude` kullanın.
- Kullanıcı standart kurulumu belirttiyse isteğe bağlı HTR seçimi için tekrar soru sormayın. `--with-htr` yalnızca kullanıcı bu kapsamı seçtiğinde kullanılır.
- Python 3.9+ ve ağ erişimini kontrol edin. Yerel erişim yoksa bilgisayara kurulum yapılmış gibi davranmayın; elle kurulum adımlarını gösterin.
- Yerel değişiklikleri, özel veritabanlarını ve diğer MCP ayarlarını koruyun. Kirli depoya zorla reset uygulamayın; gerekirse temiz bir kopyadan kurun. `--force` ile kurulum korumalarını otomatik aşmayın.
- Kurucu sonucunda `status=OK`, `smoke_test.ok=true` ve `tools_count=17` doğrulayın.
- Son olarak sohbetin MCP bağlantısından `bilgi_bankasi_ara(sorgu="ferman", limit=1)` çağırın. Araç görünmüyorsa Settings → MCP servers → Restart ve yeni sohbet adımlarını bildirin; sohbetten doğrulamayı yapılmış saymayın.
- Yerel MCP çalışması, web ChatGPT bağlantısı veya HTR okuma doğruluğu için kanıt değildir.


## Gemini CLI ve Gemini masaüstü

- Gemini CLI için `docs/KURULUM_GEMINI.md` yolunu izleyin: macOS/Linux/Raspberry Pi'de `python3 kurulum.py --client gemini`, Windows'ta `py -3 kurulum.py --client gemini`.
- Gemini for Mac ayrı bir yerel MCP bağlayıcısıdır; CLI kurucusu masaüstü ayarlarını değiştirmez. Kullanıcı izni olmadan tam dosya erişimi açmayın.
- Windows masaüstü ve web/mobil bağlantılarını yerel CLI kurulumu ile karıştırmayın. Gerçek araç çağrısı görülmeden başarılı bağlantı iddia etmeyin.
