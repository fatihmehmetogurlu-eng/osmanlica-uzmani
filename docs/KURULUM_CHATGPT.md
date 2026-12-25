# ChatGPT ile Osmanlıca Uzmanı Kullanımı

ChatGPT web ve masaüstü uygulamasında, yerel bilgisayarınızdaki dosya sisteminden tek komutla otomatik skill/MCP kurulumu **her hesap türünde desteklenmez**. Bu nedenle desteklenmeyen otomatik kurulum yöntemleri yerine, ChatGPT'de gerçekten çalışan iki yöntem aşağıda açıklanmıştır:

## Yöntem 1 — ChatGPT Projects / Custom GPT (En Kolay, Ek Sunucu Gerektirmez)
1. ChatGPT'de yeni bir **Project** (veya Custom GPT) oluşturun.
2. `skills/osmanlica-uzmani/SKILL.md` dosyasının içeriğini **Instructions (Talimatlar)** bölümüne yapıştırın.
3. İsteğe bağlı olarak `skills/osmanlica-uzmani/references/` altındaki kılavuz dosyalarını (ör. `1_Diplomatik_ve_Paleografya_El_Kitabi.md`, `transkripsiyon_ve_paleografya_kilavuzu.md` ve `siyakat/*.md`) **Project Files** bölümüne yükleyin.
4. Osmanlıca belge görselinizi sohbete yükleyip satır satır okuma isteyin.

*(Not: Bu yöntemde yerel `osmanlica_public_kb.db` ve 8 MCP aracı doğrudan çağrılmaz; ChatGPT'nin kendi görsel modeli + 11 aşamalı akademik metodoloji ve kılavuzlar kullanılır.)*

## Yöntem 2 — Uzak HTTPS MCP Bağlantısı (Destekleyen ChatGPT Planları İçin)
- ChatGPT, yerel `stdio` MCP sunucularına doğrudan bağlanamaz; yalnızca **public HTTPS (Streamable HTTP / SSE)** üzerinden erişilen ve tercihen **OAuth 2.1** ile korunan uzak MCP sunucularını destekler.
- Kendi sunucunuzda uzak MCP yayınlamak isterseniz, bu paketteki `osmanlica_public_kb.db` ve `osmanlica_mcp_server.py` araç mantığını HTTPS + kimlik doğrulama katmanı arkasında barındırabilirsiniz.

## Tam Yerel 8 MCP Aracı Deneyimi İçin
8 yerel MCP aracının tamamını (`bilgi_bankasi_ara`, `yer_adi_ara`, `rasm_ara`, `ibare_ara`, `olcu_sikke_fon_ara`, `siyakat_coz`, `ebced_hesapla`, `takvim_cevir`) ek sunucu kurmadan kullanmak için **Antigravity**, **Codex CLI** veya **Claude Code** ile `python3 kurulum.py` kurulumunu öneririz.
