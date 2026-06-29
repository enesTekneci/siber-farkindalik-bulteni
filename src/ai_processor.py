"""Gemini ile haber seçme ve sadeleştirme modülü.

Ham RSS haberlerini Gemini'ye gönderir; model son kullanıcıya uygun olanları
seçip Türkçe, jargonsuz bir dille yeniden yazar. Çıktı JSON olarak alınır.

Güvenlik/sağlamlık tasarımı:
- Modele her haber için bir 'id' verilir; model sadece bu id'yi geri döndürür.
  Gerçek link ve görsel URL'si, koddaki orijinal kayıttan eşleştirilir.
  Böylece model uydurma (halüsinasyon) URL üretemez.
- API hatasında veya bozuk JSON'da süreç çökmez; boş liste döner.
"""

from __future__ import annotations

import json
import logging
import random
import re
import time

from google import genai
from google.genai import types

from .config import Settings
from .prompts import SYSTEM_INSTRUCTION

logger = logging.getLogger(__name__)

# Sunucunun döndürdüğü önerilen bekleme süresini (retryDelay: "57s") yakalar.
# Gemini, 429 (kota) hatalarında bu bilgiyi RetryInfo içinde verir.
_RETRY_DELAY_RE = re.compile(
    r"retry[_-]?delay['\"]?\s*[:=]\s*['\"]?\s*(\d+)\s*s", re.IGNORECASE
)


def _error_code(exc: Exception) -> int | None:
    """Hatanın HTTP durum kodunu çıkarır (önce SDK alanları, sonra metin).

    503 -> sunucu yoğunluğu (geçici), 429 -> kota/hız limiti.
    """
    # google-genai APIError nesnesinde 'code' alanı bulunur
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if isinstance(code, int):
        return code

    text = str(exc).upper()
    if "503" in text or "UNAVAILABLE" in text or "OVERLOAD" in text:
        return 503
    if "429" in text or "RESOURCE_EXHAUSTED" in text or "QUOTA" in text:
        return 429
    return None


def _suggested_retry_seconds(exc: Exception) -> int | None:
    """Sunucunun önerdiği bekleme süresini (saniye) döndürür; yoksa None."""
    match = _RETRY_DELAY_RE.search(str(exc))
    return int(match.group(1)) if match else None


def _backoff_seconds(attempt: int, settings: Settings) -> float:
    """Üstel geri çekilme + rastgele sapma (jitter) ile bekleme süresi hesaplar.

    attempt 0,1,2 -> taban*1, taban*2, taban*4 ... ; üst sınır gemini_max_retry_wait.
    Jitter, aynı anda çok sayıda isteğin senkron tekrar denemesini (thundering
    herd) önler.
    """
    raw = settings.gemini_retry_base_delay * (2 ** attempt)
    capped = min(raw, float(settings.gemini_max_retry_wait))
    return capped + random.uniform(0, capped * 0.25)


def _build_model_input(entries: list[dict]) -> str:
    """Modele gönderilecek sadeleştirilmiş haber listesini JSON metnine çevirir.

    Modele yalnızca karar vermesi için gereken alanları veririz (id, başlık,
    özet, kaynak). Link ve görseli bilerek vermeyiz; onları sonra id ile
    eşleştireceğiz.
    """
    slim = [
        {
            "id": idx,
            "baslik": e["title"],
            "ozet": e["summary"],
            "kaynak": e["source"],
        }
        for idx, e in enumerate(entries)
    ]
    payload = {
        "talimat": (
            "Aşağıdaki ham haberleri değerlendir ve sistem talimatındaki "
            "kurallara göre son kullanıcıya uygun olanları seçip sadeleştir."
        ),
        "haberler": slim,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _parse_response(text: str) -> list[dict]:
    """Modelin JSON yanıtını güvenli şekilde ayrıştırır.

    Model bazen JSON'u kod bloğu (```json ... ```) içine alabilir; bu durumu
    da temizleyerek toleranslı davranırız.
    """
    if not text:
        return []

    cleaned = text.strip()

    # Olası markdown kod bloğu işaretlerini temizle
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1] if "\n" in cleaned else cleaned
        cleaned = cleaned.rsplit("```", 1)[0]
        cleaned = cleaned.strip()
        # Baştaki olası "json" etiketini at
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Gemini yanıtı JSON olarak ayrıştırılamadı: %s", exc)
        logger.debug("Ham yanıt: %s", text[:1000])
        return []

    haberler = data.get("haberler", []) if isinstance(data, dict) else []
    if not isinstance(haberler, list):
        logger.error("Beklenen 'haberler' listesi bulunamadı.")
        return []
    return haberler


def _call_model_with_retries(
    client: genai.Client,
    model: str,
    model_input: str,
    settings: Settings,
) -> tuple[list[dict] | None, str]:
    """Tek bir model için 503/429 durumlarını yöneterek istek atar.

    Dönüş ``(sonuç, durum)`` ikilisidir; ``durum`` şu üçünden biri:
        "ok"    -> başarılı, ``sonuç`` kullanılabilir
        "next"  -> bu model olmadı (yoğunluk/kota sürdü), varsa yedek modeli dene
        "fatal" -> kalıcı hata (kimlik/istek hatası), tümüyle vazgeç
    """
    max_retries = max(0, settings.gemini_max_retries)

    for attempt in range(max_retries + 1):
        try:
            response = client.models.generate_content(
                model=model,
                contents=model_input,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                    temperature=0.7,
                ),
            )
            return _parse_response(response.text), "ok"

        except Exception as exc:  # noqa: BLE001 - hata sınıflandırılıp yönetiliyor
            code = _error_code(exc)
            attempts_left = attempt < max_retries

            # 503 — sunucu yoğunluğu (geçici). Kısa, artan beklemelerle tekrar dene.
            if code == 503:
                if attempts_left:
                    wait = _backoff_seconds(attempt, settings)
                    logger.warning(
                        "Model '%s' yoğun (503). %.0f sn sonra tekrar (deneme %d/%d)...",
                        model, wait, attempt + 1, max_retries,
                    )
                    time.sleep(wait)
                    continue
                logger.warning(
                    "Model '%s' yoğunluğu sürdü (503); yedek modele geçiliyor.", model
                )
                return None, "next"

            # 429 — kota / hız limiti. Sunucunun önerdiği süreye uy.
            if code == 429:
                server_wait = _suggested_retry_seconds(exc)
                wait = (
                    server_wait
                    if server_wait is not None
                    else _backoff_seconds(attempt, settings)
                )
                # Makul bir bekleme ise bekle ve tekrar dene; aksi halde (ör. günlük
                # kota — çok uzun süre) yedek modele geç (ayrı kotası olabilir).
                if attempts_left and wait <= settings.gemini_max_retry_wait:
                    logger.warning(
                        "Model '%s' kota/limit (429). %.0f sn bekleniyor (deneme %d/%d)...",
                        model, wait, attempt + 1, max_retries,
                    )
                    time.sleep(wait)
                    continue
                logger.warning(
                    "Model '%s' kotası doldu%s; yedek modele geçiliyor.",
                    model,
                    f" (sunucu önerisi ~{server_wait} sn)" if server_wait else "",
                )
                return None, "next"

            # Diğer hatalar (401/403 kimlik, 400 istek vb.): tekrar/yedek anlamsız.
            logger.error("Model '%s' kalıcı hata verdi: %s", model, exc)
            return None, "fatal"

    return None, "next"


def curate_news(entries: list[dict], settings: Settings) -> list[dict]:
    """Ham haberleri Gemini'ye gönderir ve son kullanıcıya uygun olanları döndürür.

    Args:
        entries: ``rss_collector.collect_entries`` çıktısı.
        settings: Uygulama yapılandırması.

    Returns:
        En fazla ``settings.max_items`` adet, şu anahtarları içeren sözlük listesi:
        ``baslik``, ``ozet``, ``kategori``, ``ne_yapmali``, ``link``,
        ``image_url``, ``source``. Hata durumunda boş liste.
    """
    if not entries:
        return []

    model_input = _build_model_input(entries)

    # Denenecek model sırası: önce asıl model, sonra (varsa) yedekler.
    # Tekrarları ele; 503/429 gibi geçici hatalarda otomatik yedeğe geçilir.
    models_to_try: list[str] = []
    for model in [settings.gemini_model, *settings.gemini_fallback_models]:
        if model and model not in models_to_try:
            models_to_try.append(model)

    try:
        # İstek başına zaman aşımı (ms) — aşırı yüklü modelde sonsuz beklemeyi önler
        client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=90_000),
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("Gemini istemcisi oluşturulamadı: %s", exc)
        return []

    selected: list[dict] | None = None
    for model in models_to_try:
        logger.info(
            "Gemini'ye %d haber gönderiliyor (model: %s)...", len(entries), model
        )
        result, status = _call_model_with_retries(client, model, model_input, settings)
        if status == "ok":
            selected = result
            break
        if status == "fatal":
            # Kimlik/istek hatası: yedek model de çözmez, baştan çık.
            return []
        # status == "next": yoğunluk/kota sürdü, sıradaki yedek modele geç

    if selected is None:
        logger.error(
            "Tüm modeller denendi ama sonuç alınamadı (yoğunluk/kota sürüyor)."
        )
        return []

    # Modelin döndürdüğü id'leri orijinal kayıtlarla eşleştir (link + görsel için)
    curated: list[dict] = []
    for item in selected:
        try:
            idx = int(item.get("id"))
        except (TypeError, ValueError):
            logger.warning("Geçersiz id atlandı: %r", item.get("id"))
            continue

        if not (0 <= idx < len(entries)):
            logger.warning("Aralık dışı id atlandı: %s", idx)
            continue

        original = entries[idx]
        curated.append(
            {
                "baslik": (item.get("baslik") or original["title"]).strip(),
                "ozet": (item.get("ozet") or original["summary"]).strip(),
                "kategori": (item.get("kategori") or "Genel").strip(),
                "ne_yapmali": (item.get("ne_yapmali") or "").strip(),
                # Link ve görsel HER ZAMAN orijinal kayıttan gelir (güvenli)
                "link": original["link"],
                "image_url": original["image_url"],
                "source": original["source"],
            }
        )

    logger.info("Gemini %d haber seçti.", len(curated))

    # Güvenlik için üst sınırı koddan da uygula
    return curated[: settings.max_items]
