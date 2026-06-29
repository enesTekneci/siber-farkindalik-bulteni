"""RSS feed okuma ve normalize etme modülü.

Birden fazla RSS kaynağını okur, her haberi ortak bir sözlük yapısına çevirir,
yayın tarihine göre filtreler ve linke göre tekilleştirir.

Tasarım ilkesi: Tek bir feed'in çökmesi (zaman aşımı, bozuk XML vb.) tüm
süreci durdurmamalı. Bu yüzden her kaynak ayrı try/except içinde okunur.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from time import mktime

import feedparser

logger = logging.getLogger(__name__)

# Görseli HTML özet metninden bulmak için basit bir <img src="..."> deseni
_IMG_SRC_RE = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.IGNORECASE)

# HTML etiketlerini temizlemek için kaba bir desen (özetleri sadeleştirmek için)
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _extract_image_url(entry) -> str | None:
    """Bir RSS kaydından olası bir görsel URL'sini çıkarmayı dener.

    Sırasıyla şu alanlara bakar: media:content, media:thumbnail, enclosure
    ve son olarak özet HTML'i içindeki ilk <img> etiketi. Hiçbiri yoksa None.
    """
    # 1) media:content
    media = getattr(entry, "media_content", None)
    if media:
        for m in media:
            url = m.get("url")
            if url:
                return url

    # 2) media:thumbnail
    thumbs = getattr(entry, "media_thumbnail", None)
    if thumbs:
        for t in thumbs:
            url = t.get("url")
            if url:
                return url

    # 3) enclosure (genellikle podcast/görsel ekleri)
    for enc in getattr(entry, "enclosures", []) or []:
        if str(enc.get("type", "")).startswith("image/") and enc.get("href"):
            return enc["href"]

    # 4) Özet/içerik HTML'i içindeki ilk <img>
    html_blobs: list[str] = []
    if getattr(entry, "summary", None):
        html_blobs.append(entry.summary)
    for content in getattr(entry, "content", []) or []:
        if content.get("value"):
            html_blobs.append(content["value"])

    for blob in html_blobs:
        match = _IMG_SRC_RE.search(blob)
        if match:
            return match.group(1)

    return None


def _clean_summary(raw: str, max_len: int = 600) -> str:
    """RSS özetindeki HTML etiketlerini temizler ve uzunluğu kısaltır."""
    if not raw:
        return ""
    text = _HTML_TAG_RE.sub(" ", raw)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[:max_len].rsplit(" ", 1)[0] + "..."
    return text


def _entry_datetime(entry) -> datetime | None:
    """RSS kaydının yayın tarihini timezone-aware datetime olarak döndürür."""
    for attr in ("published_parsed", "updated_parsed"):
        struct_time = getattr(entry, attr, None)
        if struct_time:
            try:
                return datetime.fromtimestamp(mktime(struct_time), tz=timezone.utc)
            except (ValueError, OverflowError, OSError):
                continue
    return None


def collect_entries(feeds: list[str], lookback_hours: int = 48) -> list[dict]:
    """Verilen RSS kaynaklarından son ``lookback_hours`` saatteki haberleri toplar.

    Returns:
        Her biri şu anahtarları içeren sözlüklerden oluşan liste:
        ``title``, ``summary``, ``link``, ``source``, ``image_url``, ``published``.
        Linke göre tekilleştirilmiş ve (mümkünse) tarihe göre yeniden sıralanmıştır.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
    collected: list[dict] = []
    seen_links: set[str] = set()

    for feed_url in feeds:
        try:
            logger.info("RSS okunuyor: %s", feed_url)
            parsed = feedparser.parse(feed_url)

            # feedparser bozuk feed'lerde bile çökmek yerine 'bozo' bayrağı koyar
            if getattr(parsed, "bozo", False):
                logger.warning(
                    "RSS kaynağı sorunlu olabilir (%s): %s",
                    feed_url,
                    getattr(parsed, "bozo_exception", "bilinmeyen hata"),
                )

            source_title = ""
            if getattr(parsed, "feed", None):
                source_title = parsed.feed.get("title", "")

            for entry in getattr(parsed, "entries", []):
                link = (entry.get("link") or "").strip()
                title = (entry.get("title") or "").strip()
                if not link or not title:
                    continue
                if link in seen_links:
                    continue

                # Tarih filtresi: tarih çözülebiliyorsa ve eskiyse atla.
                # Tarih hiç yoksa, dahil et (bazı kaynaklar tarih vermez).
                published = _entry_datetime(entry)
                if published is not None and published < cutoff:
                    continue

                seen_links.add(link)
                collected.append(
                    {
                        "title": title,
                        "summary": _clean_summary(entry.get("summary", "")),
                        "link": link,
                        "source": source_title or feed_url,
                        "image_url": _extract_image_url(entry),
                        "published": published,
                    }
                )

        except Exception as exc:  # noqa: BLE001 - tek feed hatası süreci durdurmasın
            logger.error("RSS kaynağı okunamadı (%s): %s", feed_url, exc)
            continue

    # En yeni haberler başta olacak şekilde sırala (tarihi olmayanlar sona)
    collected.sort(
        key=lambda e: e["published"] or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )

    logger.info("Toplam %d benzersiz haber toplandı.", len(collected))
    return collected
