"""ai_processor testleri: hata sınıflandırma, backoff, 503/429 yönetimi, eşleştirme."""

import src.ai_processor as ap
from src.config import get_settings


# --------------------------------------------------------------------------
#  Yardımcılar: hata kodu, retryDelay, backoff, JSON ayrıştırma
# --------------------------------------------------------------------------
def test_error_code_classification():
    assert ap._error_code(Exception("503 UNAVAILABLE high demand")) == 503
    assert ap._error_code(Exception("429 RESOURCE_EXHAUSTED")) == 429
    assert ap._error_code(Exception("401 invalid api key")) is None


def test_suggested_retry_seconds():
    assert ap._suggested_retry_seconds(Exception("... 'retryDelay': '57s' ...")) == 57
    assert ap._suggested_retry_seconds(Exception("hiç süre yok")) is None


def test_backoff_capped():
    s = get_settings()
    # Çok büyük attempt'te bile üst sınırı (+%25 jitter) aşmamalı
    wait = ap._backoff_seconds(20, s)
    assert wait <= s.gemini_max_retry_wait * 1.25


def test_parse_response_markdown_wrapped():
    wrapped = '```json\n{"haberler": [{"id": 0, "baslik": "X"}]}\n```'
    parsed = ap._parse_response(wrapped)
    assert len(parsed) == 1 and parsed[0]["id"] == 0


def test_parse_response_broken_returns_empty():
    assert ap._parse_response("bu geçerli json değil") == []


def test_model_input_hides_link_and_image():
    """Modele link/görsel SIZMAMALI (halüsinasyon önlemi)."""
    inp = ap._build_model_input(
        [{"title": "t", "summary": "s", "link": "GIZLI", "source": "k", "image_url": "GIZLI2"}]
    )
    assert "GIZLI" not in inp and "GIZLI2" not in inp


# --------------------------------------------------------------------------
#  Sahte Gemini istemcisi ile 503/429/fallback senaryoları
# --------------------------------------------------------------------------
_OK_JSON = '{"haberler":[{"id":0,"baslik":"X","ozet":"Y","kategori":"Genel","ne_yapmali":""}]}'


class _FakeResp:
    text = _OK_JSON


class _FakeModels:
    def __init__(self, script):
        # script: {model_adi: [firlatılacak hata mesajları]} — liste boşalınca başarı
        self.script = {k: list(v) for k, v in script.items()}
        self.calls = []

    def generate_content(self, model, contents, config):
        self.calls.append(model)
        errors = self.script.get(model, [])
        if errors:
            raise Exception(errors.pop(0))
        return _FakeResp()


class _FakeClient:
    def __init__(self, script, **kwargs):  # api_key, http_options kwargs'ı yut
        self.models = _FakeModels(script)


def _entries():
    return [{"title": "t", "summary": "s", "link": "L", "source": "k", "image_url": None}]


def test_503_retries_same_model_then_succeeds():
    s = get_settings()
    inp = ap._build_model_input(_entries())
    client = _FakeClient({"m": ["503 UNAVAILABLE", "503 UNAVAILABLE"]})
    result, status = ap._call_model_with_retries(client, "m", inp, s)
    assert status == "ok" and len(result) == 1
    assert client.models.calls.count("m") == 3  # 2 hata + 1 başarı


def test_persistent_503_moves_to_next():
    s = get_settings()
    inp = ap._build_model_input(_entries())
    client = _FakeClient({"m": ["503", "503", "503"]})
    result, status = ap._call_model_with_retries(client, "m", inp, s)
    assert status == "next" and result is None


def test_429_long_quota_skips_waiting(monkeypatch):
    """Uzun retryDelay (günlük kota) için saatlerce BEKLENMEMELİ."""
    s = get_settings()
    inp = ap._build_model_input(_entries())
    slept = []
    monkeypatch.setattr(ap.time, "sleep", lambda n: slept.append(n))
    client = _FakeClient({"m": ["429 RESOURCE_EXHAUSTED 'retryDelay':'3600s'"]})
    result, status = ap._call_model_with_retries(client, "m", inp, s)
    assert status == "next"
    assert all(n < s.gemini_max_retry_wait for n in slept)  # 3600 sn beklemedi


def test_fatal_error_no_retry():
    s = get_settings()
    inp = ap._build_model_input(_entries())
    client = _FakeClient({"m": ["401 API key invalid"]})
    result, status = ap._call_model_with_retries(client, "m", inp, s)
    assert status == "fatal"


def test_curate_news_falls_back_to_secondary(monkeypatch):
    """curate_news: asıl model sürekli 503 -> yedek modelde başarı."""
    monkeypatch.setattr(
        ap.genai,
        "Client",
        lambda **kw: _FakeClient({"gemini-3.5-flash": ["503", "503", "503"]}),
    )
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash")
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "gemini-2.5-flash")
    result = ap.curate_news(_entries(), get_settings())
    assert len(result) == 1
    assert result[0]["link"] == "L"  # link orijinal kayıttan eşleşti


def test_curate_news_maps_ids_and_skips_invalid(monkeypatch):
    """Geçersiz/aralık dışı id'ler atlanmalı, geçerli olan eşleştirilmeli."""
    bad_json = (
        '{"haberler":['
        '{"id":0,"baslik":"İyi","ozet":"o","kategori":"k","ne_yapmali":""},'
        '{"id":99,"baslik":"Aralık dışı","ozet":"o"},'
        '{"id":"abc","baslik":"Geçersiz id","ozet":"o"}'
        "]}"
    )

    class _Resp:
        text = bad_json

    class _M:
        def generate_content(self, model, contents, config):
            return _Resp()

    class _C:
        def __init__(self, **kw):
            self.models = _M()

    monkeypatch.setattr(ap.genai, "Client", lambda **kw: _C())
    result = ap.curate_news(_entries(), get_settings())
    assert len(result) == 1  # sadece id=0 geçerli
    assert result[0]["baslik"] == "İyi"
