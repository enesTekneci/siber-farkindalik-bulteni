# 🛡️ Siber Farkındalık Bülteni

[![CI](https://github.com/enesTekneci/siber-farkindalik-bulteni/actions/workflows/ci.yml/badge.svg)](https://github.com/enesTekneci/siber-farkindalik-bulteni/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Teknik olmayan son kullanıcılar için **sade, anlaşılır ve korkutmayan** bir
siber güvenlik farkındalık bülteni üreten Python aracı.

Araç; güvenilir RSS kaynaklarından güvenlik haberlerini toplar, **Google
Gemini** ile bunları herkesin anlayabileceği bir dile çevirip filtreler ve
**Gmail SMTP** üzerinden şık bir HTML e-posta olarak gönderir.

> **Amaç:** İnsanları korkutmak değil, "Bu olay nedir ve beni nasıl etkiler?"
> sorusunu sade bir dille yanıtlayarak farkındalık yaratmak.

---

## ✨ Özellikler

- 📰 **Çoklu RSS kaynağı** – Türkçe (USOM) ve uluslararası kaynakları birlikte okur.
- 🤖 **Yapay zekâ ile sadeleştirme** – Gemini, jargonu temizler ve "ne yapmalı?" önerisi ekler.
- 🖼️ **Dayanıklı görsel yönetimi** – Görsel çekilemezse/bozuksa/zaman aşımına uğrarsa **hata fırlatmaz**, e-postayı görselsiz gönderir. Görseller e-postaya gömülür (CID), uzak görsel engellemelerinden etkilenmez.
- 🔁 **Tekrar önleme** – Daha önce gönderilen haberler tekrar gönderilmez.
- 🔒 **Güvenli yapılandırma** – API anahtarı, SMTP şifresi vb. **koda gömülmez**; `.env` ile yönetilir ve `.gitignore` ile korunur.
- 💻 **Çapraz platform** – macOS (geliştirme) ve Ubuntu (sunucu) üzerinde aynı şekilde çalışır.
- 🧪 **Önizleme modu** – `--dry-run` ile e-posta göndermeden HTML çıktısını dosyaya kaydeder.

---

## 📁 Proje Yapısı

```
siber-farkindalik-bulteni/
├── main.py                 # Ana giriş noktası (akışı yönetir)
├── requirements.txt        # Üretim bağımlılıkları
├── requirements-dev.txt    # Test/geliştirme bağımlılıkları (pytest)
├── pyproject.toml          # pytest yapılandırması
├── .env.example            # Örnek ortam değişkenleri (kopyalanır -> .env)
├── .gitignore              # .env, state/, output/, loglar vb. korunur
├── README.md
├── CONTRIBUTING.md         # Katkı rehberi
├── LICENSE                 # MIT
├── setup.sh                # Ubuntu otomatik kurulum (venv + systemd)
├── siber-bulten.service    # systemd servis tanımı (ne çalışacak)
├── siber-bulten.timer      # systemd zamanlayıcı (her gün 09:00)
├── .github/workflows/
│   └── ci.yml              # GitHub Actions CI (pytest, Python 3.10–3.13)
├── src/
│   ├── __init__.py
│   ├── config.py           # .env okuma ve doğrulama
│   ├── prompts.py          # Gemini sistem talimatı (system instruction)
│   ├── rss_collector.py    # RSS okuma ve normalize etme
│   ├── ai_processor.py     # Gemini ile seçme + sadeleştirme (503/429 dayanıklılığı)
│   ├── image_handler.py    # Hata toleranslı görsel indirme
│   ├── email_builder.py    # HTML e-posta oluşturma (görsel gömme)
│   ├── email_sender.py     # SMTP ile gönderim
│   └── state.py            # Gönderilenlerin takibi (tekrar önleme)
└── tests/                  # pytest test paketi (çevrimdışı, deterministik)
    ├── conftest.py
    ├── test_config.py
    ├── test_rss_collector.py
    ├── test_email_builder.py
    └── test_ai_processor.py
```

---

## 🔑 Ön Hazırlık: Anahtarları Alma

### 1) Gemini API Anahtarı
1. https://aistudio.google.com/app/apikey adresine gidin.
2. "Create API key" ile bir anahtar oluşturun.
3. Anahtarı kopyalayın; birazdan `.env` dosyasına yapıştıracaksınız.

> **Model adı notu:** Varsayılan model `gemini-3.5-flash`. Anahtarınız veya
> bölgeniz bu modele erişemiyorsa `gemini-2.5-flash` ya da `gemini-2.0-flash`
> kullanabilirsiniz. Bunu `.env` içindeki `GEMINI_MODEL` ile ayarlarsınız.

### 2) Gmail Uygulama Şifresi (App Password)
Gmail, normal şifrenizle SMTP girişine izin vermez. Şu adımları izleyin:
1. Google hesabınızda **2 Adımlı Doğrulama**'yı açın:
   https://myaccount.google.com/security
2. Ardından bir **Uygulama Şifresi** oluşturun:
   https://myaccount.google.com/apppasswords
3. Oluşan 16 haneli şifreyi kopyalayın (boşlukları silebilirsiniz) ve `.env`
   içindeki `SMTP_PASSWORD` alanına yazın.

---

## 🍏 Kurulum — macOS (Geliştirme)

```bash
# 1. Projeyi alın
git clone <repo-adresiniz>.git
cd siber-farkindalik-bulteni

# 2. Python 3.10+ kurulu mu kontrol edin (yoksa: brew install python)
python3 --version

# 3. Sanal ortam oluşturup etkinleştirin
python3 -m venv .venv
source .venv/bin/activate

# 4. Bağımlılıkları kurun
pip install --upgrade pip
pip install -r requirements.txt

# 5. Ortam dosyasını hazırlayın ve düzenleyin
cp .env.example .env
# .env dosyasını bir editörle açıp kendi anahtarlarınızı girin (örn: nano .env)

# 6. Önce gönderim YAPMADAN test edin (HTML önizleme üretir)
python main.py --dry-run
# -> output/onizleme.html dosyasını tarayıcıda açıp görünümü kontrol edin

# 7. Her şey iyiyse gerçek gönderimi çalıştırın
python main.py
```

---

## 🐧 Kurulum — Ubuntu (Canlı Sunucu)

```bash
# 1. Sistem paketleri (python3 ve venv)
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git

# 2. Projeyi alın
git clone <repo-adresiniz>.git
cd siber-farkindalik-bulteni

# 3. Sanal ortam
python3 -m venv .venv
source .venv/bin/activate

# 4. Bağımlılıklar
pip install --upgrade pip
pip install -r requirements.txt

# 5. Ortam dosyası
cp .env.example .env
nano .env   # anahtarlarınızı girin, kaydedin (Ctrl+O, Enter, Ctrl+X)

# 6. Test
python main.py --dry-run

# 7. Gerçek çalıştırma
python main.py
```

## ⏰ Otomatik Çalıştırma — Ubuntu

Bülteni her gün otomatik göndermek için iki yöntem sunulur. **Üretim/sunucu
için systemd önerilir** (izole kullanıcı, kaynak limitleri, güvenlik
sıkılaştırmaları, journald loglama). Hızlı/basit kurulum için cron yeterlidir.

### Yöntem A — systemd (önerilen)

Projeyle birlikte gelen üç dosya bu işi yapar:
`setup.sh`, `siber-bulten.service`, `siber-bulten.timer`.

**Otomatik kurulum (tek komut):**

```bash
# Proje dosyalarının bulunduğu klasörde:
sudo bash setup.sh
```

`setup.sh` şunları yapar: sistem paketlerini kurar, yetkisiz `siberbulten`
kullanıcısını oluşturur, projeyi `/opt/siber-bulten/` altına kopyalar, sanal
ortam + bağımlılıkları kurar, dosya izinlerini güvenli ayarlar (`.env` → 600),
systemd service + timer'ı kurup etkinleştirir (her gün 09:00).

Kurulumdan sonra **`.env`'i doldurmayı unutmayın** ve elle bir test çalıştırın:

```bash
sudo nano /opt/siber-bulten/.env          # GEMINI_API_KEY, SMTP_*, EMAIL_TO
sudo systemctl start siber-bulten.service # Timer'ı beklemeden hemen çalıştır
sudo journalctl -u siber-bulten.service -f # Canlı log takibi
```

**Yönetim komutları:**

```bash
sudo systemctl status siber-bulten.timer    # Timer aktif mi?
systemctl list-timers | grep siber-bulten   # Sonraki çalışma ne zaman?
sudo systemctl start siber-bulten.service   # Hemen çalıştır
sudo journalctl -u siber-bulten.service --since today   # Bugünün logları
sudo systemctl stop siber-bulten.timer      # Durdur
sudo systemctl disable siber-bulten.timer   # Açılışta çalışmasın
```

**Çalışma saatini değiştirme:** `OnCalendar` satırını düzenleyin, ardından
yeniden yükleyin:

```bash
sudo nano /etc/systemd/system/siber-bulten.timer
# Örnekler:
#   Her gün 08:30           -> OnCalendar=*-*-* 08:30:00
#   Hafta içi 09:00         -> OnCalendar=Mon..Fri *-*-* 09:00:00
#   Günde iki kez (09 & 21) -> OnCalendar=*-*-* 09,21:00:00
sudo systemctl daemon-reload
sudo systemctl restart siber-bulten.timer
```

> **⚠️ Saat dilimi:** Timer, sunucunun saat dilimine göre çalışır. Sunucu
> UTC'deyse Türkiye saatiyle 09:00 için:
> `sudo timedatectl set-timezone Europe/Istanbul`

> **Not (loglama):** systemd kurulumunda uygulama logları journald'a yazılır;
> ayrı bir log dosyası tutulmaz. `journalctl -u siber-bulten.service` ile
> erişirsiniz.

**Kaldırma:**

```bash
sudo systemctl disable --now siber-bulten.timer
sudo rm /etc/systemd/system/siber-bulten.{service,timer}
sudo systemctl daemon-reload
sudo rm -rf /opt/siber-bulten
sudo userdel siberbulten
```

### Yöntem B — cron (basit)

systemd kullanmak istemiyorsanız:

```bash
mkdir -p logs        # cron log klasörü
crontab -e
```

Açılan dosyaya şu satırı ekleyin (yolları kendinize göre düzenleyin):

```cron
0 9 * * * cd /home/KULLANICI/siber-farkindalik-bulteni && /home/KULLANICI/siber-farkindalik-bulteni/.venv/bin/python main.py >> logs/cron.log 2>&1
```

> Not: cron sanal ortamı otomatik etkinleştirmez; bu yüzden doğrudan
> `.venv/bin/python` yolunu kullanıyoruz.

---

## ⚙️ Yapılandırma (`.env`)

| Değişken         | Zorunlu | Açıklama                                                        |
|------------------|:------:|-----------------------------------------------------------------|
| `GEMINI_API_KEY` |   ✅   | Google AI Studio'dan alınan API anahtarı.                       |
| `GEMINI_MODEL`   |   –    | Model adı. Varsayılan: `gemini-3.5-flash`.                      |
| `GEMINI_FALLBACK_MODELS` | – | 503/429'da sırayla denenecek yedekler. Varsayılan: `gemini-2.5-flash,gemini-2.0-flash`. |
| `GEMINI_MAX_RETRIES` | – | Bir model için maks. tekrar sayısı. Varsayılan: `3`.        |
| `GEMINI_RETRY_BASE_DELAY` | – | Backoff taban süresi (sn). Varsayılan: `2.0` (→ 2, 4, 8…).  |
| `GEMINI_MAX_RETRY_WAIT` | – | Tek seferde beklenecek maks. süre (sn). Varsayılan: `45`.    |
| `SMTP_HOST`      |   –    | Varsayılan: `smtp.gmail.com`.                                   |
| `SMTP_PORT`      |   –    | Varsayılan: `587` (STARTTLS).                                   |
| `SMTP_USER`      |   ✅   | Gönderen Gmail adresi.                                          |
| `SMTP_PASSWORD`  |   ✅   | Gmail **Uygulama Şifresi** (normal şifre değil).               |
| `EMAIL_FROM`     |   –    | Görünen gönderen. Boşsa `SMTP_USER` kullanılır.                |
| `EMAIL_TO`       |   ✅   | Alıcı(lar). Birden fazlası için virgülle ayırın.               |
| `MAX_ITEMS`      |   –    | Bültendeki en fazla haber sayısı. Varsayılan: `5`.             |
| `LOOKBACK_HOURS` |   –    | Kaç saat geriye bakılacağı. Varsayılan: `48`.                  |
| `LOG_LEVEL`      |   –    | `DEBUG`/`INFO`/`WARNING`/`ERROR`. Varsayılan: `INFO`.          |
| `RSS_FEEDS`      |   –    | Virgülle ayrılmış kaynak listesi. Boşsa `config.py` varsayılanları. |

---

## 🛟 Gemini Dayanıklılığı (kota & yoğunluk)

Gemini API zaman zaman geçici hatalar döndürebilir; kod bunları otomatik yönetir:

- **503 (servis yoğun):** Aynı modelde, üstel artan beklemelerle (`2 → 4 → 8` sn
  + jitter) `GEMINI_MAX_RETRIES` kadar tekrar denenir. Hâlâ olmazsa **yedek
  modele** geçilir.
- **429 (kota / hız limiti):** Sunucunun önerdiği `retryDelay` dikkate alınır.
  Süre makulse (`GEMINI_MAX_RETRY_WAIT` altındaysa) beklenip tekrar denenir;
  günlük kota gibi uzun süreliyse **boşuna beklenmez**, doğrudan yedek modele
  geçilir (yedeklerin ayrı kotası olabilir).
- **Kalıcı hatalar (401/403/400):** Tekrar denemek anlamsız olduğundan süreç
  net bir log ile temiz biçimde sonlanır; bülten o gün atlanır, çökme olmaz.

> Tüm modeller tükenirse e-posta gönderilmez ve haberler "görüldü" olarak
> **işaretlenmez** — böylece bir sonraki çalıştırmada aynı haberler yeniden denenir.

---

## 🔒 Güvenlik Notları

- `.env` dosyası **asla** sürüm kontrolüne girmez (`.gitignore` ile korunur).
  Gerçek anahtarlarınızı yalnızca `.env` içine yazın, `.env.example` içine **yazmayın**.
- Anahtar sızdıysa derhal **iptal edip yeniden oluşturun** (Gemini anahtarı ve
  Gmail uygulama şifresi tek tıkla yenilenebilir).
- Sunucuda `.env` dosyasının izinlerini kısıtlayın: `chmod 600 .env`.
- Kod, haber metinlerini HTML'e gömerken kaçışlar (escape) uygular; böylece
  kaynaklı içerik biçimi bozmaz.

---

## 🧰 Sık Karşılaşılan Sorunlar

| Belirti | Olası neden / çözüm |
|---|---|
| `Zorunlu ortam değişkeni eksik: 'GEMINI_API_KEY'` | `.env` oluşturulmamış veya alan boş. `cp .env.example .env` yapıp doldurun. |
| `SMTP kimlik doğrulama hatası` | Normal Gmail şifresi kullanılmış. **Uygulama Şifresi** oluşturun. (Şifredeki boşluklar otomatik temizlenir.) |
| `Model ... yoğun (503)` / `kotası doldu (429)` | Geçici; kod otomatik tekrar dener ve yedek modele geçer. Sürekli yaşıyorsanız `GEMINI_FALLBACK_MODELS`'i genişletin veya kotanızı yükseltin. |
| Görseller e-postada görünmüyor | Bazı kaynaklar görsel vermez; bu beklenen davranıştır, metin yine de gelir. |
| `ModuleNotFoundError` | Sanal ortam etkin değil. `source .venv/bin/activate` ve `pip install -r requirements.txt`. |
| Gemini "uygun haber yok" diyor | `LOOKBACK_HOURS` değerini artırın veya RSS kaynaklarını çoğaltın. |

---

## 🧪 Testler

Testler ağ ya da gerçek API anahtarı gerektirmez (hepsi izole/çevrimdışıdır):

```bash
pip install -r requirements-dev.txt
python -m pytest          # tüm test paketi
```

Her push ve pull request'te GitHub Actions aynı testleri Python 3.10–3.13
üzerinde otomatik çalıştırır (bkz. [`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

---

## 🤝 Katkı

Katkılar (yeni RSS kaynakları, dil iyileştirmeleri, e-posta şablonu)
memnuniyetle karşılanır. Ayrıntılar için [CONTRIBUTING.md](CONTRIBUTING.md)
dosyasına bakın.

## 📄 Lisans

Bu proje [MIT Lisansı](LICENSE) ile yayımlanmıştır.

> Bu bülten otomatik bir farkındalık çalışmasıdır; haber metinleri yapay zekâ
> ile sadeleştirilir. Kritik kararlar için her zaman orijinal kaynağı inceleyin.
