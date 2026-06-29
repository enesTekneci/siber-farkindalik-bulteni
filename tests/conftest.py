"""Ortak test yapılandırması.

Testler gerçek bir `.env` ya da ağ gerektirmez. Burada zorunlu ortam
değişkenlerine güvenli sahte (dummy) değerler atayarak `get_settings()`'in
testlerde sorunsuz çalışmasını sağlıyoruz.
"""

import os

import pytest


@pytest.fixture(autouse=True)
def _dummy_env(monkeypatch):
    """Her testten önce ortamı deterministik hale getirir.

    Zorunlu alanları sahte değerlerle doldurur; geliştiricinin yerel `.env`
    dosyasından sızabilecek opsiyonel alanları temizler ki testler her
    ortamda (yerelde de CI'da da) aynı sonucu versin.
    """
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("SMTP_USER", "tester@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "abcd efgh ijkl mnop")
    monkeypatch.setenv("EMAIL_TO", "alici@ornek.com")
    # Hızlı testler için kısa backoff
    monkeypatch.setenv("GEMINI_RETRY_BASE_DELAY", "0.001")
    monkeypatch.setenv("GEMINI_MAX_RETRIES", "2")
    # Yerel .env'den sızabilecek opsiyonelleri temizle (varsayılan davranış test edilsin)
    for opt in ("EMAIL_FROM", "GEMINI_MODEL", "GEMINI_FALLBACK_MODELS", "RSS_FEEDS",
                "MAX_ITEMS", "LOOKBACK_HOURS"):
        monkeypatch.delenv(opt, raising=False)
    yield
