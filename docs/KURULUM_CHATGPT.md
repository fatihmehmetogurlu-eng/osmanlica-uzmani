# ChatGPT ile Osmanlıca Uzmanı Kullanımı (v3.2.5)

ChatGPT web ve masaüstü uygulamasında, yerel bilgisayarınızdaki dosya sisteminden tek komutla otomatik skill/MCP kurulumu **her hesap türünde desteklenmez**. Bu nedenle desteklenmeyen otomatik kurulum yöntemleri yerine, ChatGPT'de gerçekten çalışan iki yöntem aşağıda açıklanmıştır:

## Yöntem 1 — ChatGPT Projects / Custom GPT (En Kolay, Ek Sunucu Gerektirmez)
1. ChatGPT'de yeni bir **Project** (veya Custom GPT) oluşturun.
2. `skills/osmanlica-uzmani/SKILL.md` dosyasının içeriğini **Instructions (Talimatlar)** bölümüne yapıştırın.
3. İsteğe bağlı olarak `skills/osmanlica-uzmani/references/` altındaki kılavuz dosyalarını (ör. `1_Diplomatik_ve_Paleografya_El_Kitabi.md`, `transkripsiyon_ve_paleografya_kilavuzu.md`, `hat_atlasi.md` ve `siyakat/*.md`) **Project Files** bölümüne yükleyin.
4. Osmanlıca belge görselinizi sohbete yükleyip satır satır okuma isteyin.

*(Not: Bu yöntemde yerel `osmanlica_public_kb.db` ve 17 MCP aracı doğrudan çağrılmaz; ChatGPT'nin kendi görsel modeli + 11 aşamalı akademik metodoloji ve kılavuzlar kullanılır.)*

## Yöntem 2 — Uzak HTTPS MCP Bağlantısı (Destekleyen ChatGPT Planları İçin)
- ChatGPT, yerel `stdio` MCP sunucularına doğrudan bağlanamaz; yalnızca **public HTTPS (Streamable HTTP / SSE)** üzerinden erişilen ve tercihen **OAuth 2.1** ile korunan uzak MCP sunucularını destekler.
- Kendi sunucunuzda uzak MCP yayınlamak isterseniz, bu paketteki `osmanlica_public_kb.db` ve `osmanlica_mcp_server.py` araç mantığını HTTPS + kimlik doğrulama katmanı arkasında barındırabilirsiniz.

## Tam Yerel 17 MCP Aracı Deneyimi İçin
17 yerel MCP aracının tamamını (`belge_hazirla`, `satir_bol`, `bolge_yakinlastir`, `metin_dogrula`, `rasm_ara`, `satir_rasm_coz`, `duzeltme_kaydet`, `gorsel_kelime_ara`, `satir_htr_oku`, `bilgi_bankasi_ara`, `yer_adi_ara`, `ibare_ara`, `olcu_sikke_fon_ara`, `siyakat_coz`, `ebced_hesapla`, `takvim_cevir`, `pagexml_iiif_islem`) ek sunucu kurmadan kullanmak için **Antigravity**, **Codex CLI** veya **Claude Code** ile `python3 kurulum.py` kurulumunu öneririz.
