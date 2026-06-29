"""Görsel indirme modülü - hata toleranslı.

KRİTİK GEREKSİNİM: Görsel çekilemezse, bozuksa veya zaman aşımına uğrarsa
kod ASLA hata fırlatmaz. Böyle durumlarda ``None`` döner ve e-posta görsel
olmadan (sadece metin) gönderilmeye devam eder.
"""

from __future__ import annotations

import logging

import requests

logger = logging.getLogger(__name__)

# Tarayıcı gibi davranan basit bir User-Agent (bazı siteler botları engeller)
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; SiberFarkindalikBot/1.0; "
        "+https://example.com/bot)"
    )
}

# İndirilecek görsel için üst sınır (e-postayı şişirmemek için ~5 MB)
_MAX_IMAGE_BYTES = 5 * 1024 * 1024

# İndirme zaman aşımı (saniye) - (bağlantı, okuma)
_TIMEOUT = (5, 10)


def fetch_image(url: str | None) -> tuple[bytes, str] | None:
    """Bir görseli güvenli şekilde indirir.

    Args:
        url: Görsel adresi (None olabilir).

    Returns:
        Başarılıysa ``(görsel_baytları, mime_tipi)`` ikilisi;
        herhangi bir sorunda ``None``. Bu fonksiyon hiçbir koşulda
        istisna (exception) yükseltmez.
    """
    if not url:
        return None

    try:
        response = requests.get(
            url,
            headers=_HEADERS,
            timeout=_TIMEOUT,
            stream=True,
            allow_redirects=True,
        )
        response.raise_for_status()

        # İçerik tipi gerçekten görsel mi?
        content_type = response.headers.get("Content-Type", "").split(";")[0].strip()
        if not content_type.startswith("image/"):
            logger.warning(
                "Görsel değil, atlanıyor (%s): content-type=%s", url, content_type
            )
            return None

        # Boyutu kontrol ederek baytları topla (çok büyükse iptal et)
        chunks = bytearray()
        for chunk in response.iter_content(chunk_size=8192):
            if not chunk:
                continue
            chunks.extend(chunk)
            if len(chunks) > _MAX_IMAGE_BYTES:
                logger.warning("Görsel çok büyük, atlanıyor (%s)", url)
                return None

        if not chunks:
            logger.warning("Görsel boş geldi, atlanıyor (%s)", url)
            return None

        logger.info("Görsel indirildi (%d bayt): %s", len(chunks), url)
        return bytes(chunks), content_type

    except requests.exceptions.Timeout:
        logger.warning("Görsel zaman aşımına uğradı, görselsiz devam: %s", url)
    except requests.exceptions.RequestException as exc:
        logger.warning("Görsel indirilemedi, görselsiz devam (%s): %s", url, exc)
    except Exception as exc:  # noqa: BLE001 - beklenmedik hiçbir şey süreci durdurmasın
        logger.warning("Görselde beklenmedik hata, görselsiz devam (%s): %s", url, exc)

    return None
