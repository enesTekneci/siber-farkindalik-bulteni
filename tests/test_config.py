"""config modülü testleri: doğrulama, şifre temizleme, varsayılanlar."""

import pytest

from src.config import _clean_app_password, get_settings


def test_get_settings_basic():
    s = get_settings()
    assert s.gemini_api_key == "test-key"
    assert s.email_to == ["alici@ornek.com"]
    assert s.gemini_model  # boş olmamalı (varsayılan dolu)


def test_missing_required_raises(monkeypatch):
    """Zorunlu bir alan boşsa anlaşılır bir ValueError fırlatılmalı."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        get_settings()


def test_email_to_split(monkeypatch):
    monkeypatch.setenv("EMAIL_TO", "a@x.com, b@y.com ,c@z.com")
    s = get_settings()
    assert s.email_to == ["a@x.com", "b@y.com", "c@z.com"]


def test_app_password_cleaning_normal_space():
    # Gmail ekranındaki 4'lü gruplar (normal boşluk)
    assert _clean_app_password("abcd efgh ijkl mnop") == "abcdefghijklmnop"


def test_app_password_cleaning_nbsp():
    # Kopyala-yapıştırdan gelen kırılmaz boşluk (\xa0) de temizlenmeli
    assert _clean_app_password("abcd\xa0efgh\xa0ijkl\xa0mnop") == "abcdefghijklmnop"


def test_settings_password_is_clean():
    s = get_settings()
    assert s.smtp_password == "abcdefghijklmnop"
    assert s.smtp_password.isascii()


def test_fallback_models_default():
    s = get_settings()
    assert "gemini-2.5-flash" in s.gemini_fallback_models


def test_fallback_models_override(monkeypatch):
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "model-a, model-b")
    s = get_settings()
    assert s.gemini_fallback_models == ["model-a", "model-b"]


def test_email_from_defaults_to_user(monkeypatch):
    monkeypatch.delenv("EMAIL_FROM", raising=False)
    s = get_settings()
    assert s.email_from == "tester@gmail.com"
