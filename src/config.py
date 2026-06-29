"""Merkezi yapılandırma modülü.

Tüm hassas veriler (.env) ve davranış ayarları buradan okunur.
Hiçbir API anahtarı veya şifre koda gömülü (hardcoded) DEĞİLDİR.

İşletim sisteminden bağımsızlık için tüm yollar ``pathlib.Path`` ile
kurulur; bu sayede kod hem macOS hem de Ubuntu üzerinde aynı çalışır.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# --- Proje kök dizini (işletim sisteminden bağımsız) ---
# __file__ -> .../siber-farkindalik-bulteni/src/config.py
# .parent.parent -> .../siber-farkindalik-bulteni
BASE_DIR: Path = Path(__file__).resolve().parent.parent

# .env dosyasını proje kökünden yükle (yoksa sessizce devam eder)
load_dotenv(BASE_DIR / ".env")

# Uygulama durumunun (gönderilen haberler) tutulacağı klasör
STATE_DIR: Path = BASE_DIR / "state"

# --- Varsayılan RSS kaynakları ---
# Bunlar düzenlenebilir örneklerdir. Türkçe ve uluslararası kaynaklar
# karışıktır; Gemini, İngilizce haberleri Türkçeye uyarlayacaktır.
# Kendi güvenilir kaynaklarınızı .env içindeki RSS_FEEDS ile ekleyebilir
# ya da bu listeyi doğrudan değiştirebilirsiniz.
DEFAULT_FEEDS: list[str] = [
    # Türkiye - USOM (Ulusal Siber Olaylara Müdahale Merkezi)
    "https://www.usom.gov.tr/rss/tehdit.rss",
    "https://www.usom.gov.tr/rss/duyuru.rss",
    # Uluslararası (son kullanıcıyı ilgilendiren güvenlik haberleri)
    "https://www.bleepingcomputer.com/feed/",
    "https://feeds.feedburner.com/TheHackersNews",
    "https://krebsonsecurity.com/feed/",
]


def _get_required(key: str) -> str:
    """Zorunlu bir ortam değişkenini okur; yoksa açıklayıcı hata verir."""
    value = os.getenv(key, "").strip()
    if not value:
        raise ValueError(
            f"Zorunlu ortam değişkeni eksik: '{key}'. "
            f"Lütfen .env dosyanızı kontrol edin (.env.example dosyasını örnek alın)."
        )
    return value


def _get_int(key: str, default: int) -> int:
    """Tam sayı bir ortam değişkenini güvenli şekilde okur."""
    raw = os.getenv(key, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _get_float(key: str, default: float) -> float:
    """Ondalıklı bir ortam değişkenini güvenli şekilde okur."""
    raw = os.getenv(key, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _clean_app_password(value: str) -> str:
    """Uygulama şifresindeki boşlukları temizler.

    Gmail uygulama şifreleri ekranda 4'lü gruplar halinde BOŞLUKLU gösterilir
    (örn. "abcd efgh ijkl mnop") ama bu boşluklar şifrenin parçası DEĞİLDİR.
    Kopyala-yapıştır sırasında araya normal boşluk ya da kırılmaz boşluk
    (\\xa0) karışabilir; bunlar temizlenmezse SMTP girişi ASCII kodlama
    hatası verir. Bu yüzden tüm boşluk türlerini siliyoruz.
    """
    return "".join(value.split())


@dataclass(frozen=True)
class Settings:
    """Uygulamanın tüm yapılandırmasını taşıyan değişmez (immutable) veri sınıfı."""

    # Gemini
    gemini_api_key: str
    gemini_model: str

    # SMTP / e-posta
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    email_from: str
    email_to: list[str]

    # Davranış
    rss_feeds: list[str] = field(default_factory=list)
    # Asil model 503/429 (yogunluk/limit) verirse sirayla denenecek yedekler
    gemini_fallback_models: list[str] = field(default_factory=list)
    # Yeniden deneme politikasi (503 yogunluk / 429 kota durumlari icin)
    gemini_max_retries: int = 3          # Bir model icin maks tekrar sayisi
    gemini_retry_base_delay: float = 2.0  # Backoff taban suresi (sn): 2, 4, 8...
    gemini_max_retry_wait: int = 45       # Tek seferde beklenecek maks sure (sn)
    max_items: int = 5
    lookback_hours: int = 48
    log_level: str = "INFO"

    # Yollar
    base_dir: Path = BASE_DIR
    state_dir: Path = STATE_DIR


def get_settings() -> Settings:
    """`.env` ve varsayılanlardan tam yapılandırmayı üretir ve doğrular.

    Zorunlu alanlar eksikse anlaşılır bir hata fırlatır; böylece program
    yarı yapılandırılmış halde çalışmaya başlamaz.
    """
    # Alıcı listesini virgülle ayır, boşlukları temizle
    email_to_raw = _get_required("EMAIL_TO")
    email_to = [addr.strip() for addr in email_to_raw.split(",") if addr.strip()]
    if not email_to:
        raise ValueError("EMAIL_TO en az bir geçerli e-posta adresi içermelidir.")

    # RSS kaynakları: .env'de tanımlıysa onu kullan, yoksa varsayılan listeyi
    feeds_raw = os.getenv("RSS_FEEDS", "").strip()
    if feeds_raw:
        rss_feeds = [u.strip() for u in feeds_raw.split(",") if u.strip()]
    else:
        rss_feeds = list(DEFAULT_FEEDS)

    # Yedek modeller: asil model geçici hata verirse sırayla denenir
    fallback_raw = os.getenv("GEMINI_FALLBACK_MODELS", "").strip()
    if fallback_raw:
        gemini_fallback_models = [m.strip() for m in fallback_raw.split(",") if m.strip()]
    else:
        gemini_fallback_models = ["gemini-2.5-flash", "gemini-2.0-flash"]

    return Settings(
        gemini_api_key=_get_required("GEMINI_API_KEY"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash").strip(),
        smtp_host=os.getenv("SMTP_HOST", "smtp.gmail.com").strip(),
        smtp_port=_get_int("SMTP_PORT", 587),
        smtp_user=_get_required("SMTP_USER"),
        smtp_password=_clean_app_password(_get_required("SMTP_PASSWORD")),
        email_from=os.getenv("EMAIL_FROM", "").strip() or _get_required("SMTP_USER"),
        email_to=email_to,
        rss_feeds=rss_feeds,
        gemini_fallback_models=gemini_fallback_models,
        gemini_max_retries=_get_int("GEMINI_MAX_RETRIES", 3),
        gemini_retry_base_delay=_get_float("GEMINI_RETRY_BASE_DELAY", 2.0),
        gemini_max_retry_wait=_get_int("GEMINI_MAX_RETRY_WAIT", 45),
        max_items=_get_int("MAX_ITEMS", 5),
        lookback_hours=_get_int("LOOKBACK_HOURS", 48),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
    )
