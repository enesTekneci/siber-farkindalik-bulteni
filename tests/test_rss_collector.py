"""rss_collector modülü testleri: görsel çıkarma, özet temizleme, tarih."""

import feedparser

from src.rss_collector import _clean_summary, _entry_datetime, _extract_image_url

# Gömülü örnek RSS — ağ gerektirmez
_RSS = """<?xml version="1.0"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">
<channel><title>Test Kaynak</title>
<item>
  <title>Ornek Haber</title>
  <link>https://ornek.com/haber</link>
  <description>&lt;p&gt;Bu bir &lt;b&gt;test&lt;/b&gt; ozetidir.&lt;/p&gt;</description>
  <media:content url="https://ornek.com/medya.jpg" />
  <pubDate>Mon, 16 Jun 2025 10:00:00 +0000</pubDate>
</item>
<item>
  <title>Gorselsiz Haber</title>
  <link>https://ornek.com/haber2</link>
  <description>Sade metin ozet.</description>
</item>
</channel></rss>"""


def _entries():
    return feedparser.parse(_RSS).entries


def test_extract_image_from_media_content():
    assert _extract_image_url(_entries()[0]) == "https://ornek.com/medya.jpg"


def test_extract_image_none_when_absent():
    assert _extract_image_url(_entries()[1]) is None


def test_extract_image_from_summary_html():
    entry = feedparser.parse(
        '<rss version="2.0"><channel><item>'
        '<title>t</title><link>l</link>'
        '<description>&lt;img src="https://x.com/a.png"/&gt; metin</description>'
        "</item></channel></rss>"
    ).entries[0]
    assert _extract_image_url(entry) == "https://x.com/a.png"


def test_clean_summary_strips_html():
    cleaned = _clean_summary(_entries()[0].get("description", ""))
    assert "<" not in cleaned
    assert "test" in cleaned


def test_clean_summary_truncates():
    long_text = "kelime " * 300
    out = _clean_summary(long_text, max_len=50)
    assert len(out) <= 54  # 50 + "..." payı
    assert out.endswith("...")


def test_entry_datetime_parsed():
    assert _entry_datetime(_entries()[0]) is not None


def test_entry_datetime_missing():
    assert _entry_datetime(_entries()[1]) is None
