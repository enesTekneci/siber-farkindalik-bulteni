"""email_builder modülü testleri: MIME yapısı, CID gömme, escape, görselsiz devam."""

import src.email_builder as eb
from src.config import get_settings

# Gerçek 1x1 PNG baytları (görsel başarıyla indirildi senaryosu)
_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00"
    b"\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _items():
    return [
        {
            "baslik": "Android güncellemesi & <script>alert(1)</script>",
            "ozet": "Önemli bir güncelleme çıktı.",
            "kategori": "Android",
            "ne_yapmali": "Telefonunuzu güncelleyin.",
            "link": "https://ornek.com/1",
            "image_url": "https://ornek.com/img.png",
            "source": "Test",
        },
        {
            "baslik": "Görselsiz haber",
            "ozet": "Bu haberin görseli çekilemedi.",
            "kategori": "Genel",
            "ne_yapmali": "",
            "link": "https://ornek.com/2",
            "image_url": "BOZUK",
            "source": "Test",
        },
    ]


def _build(monkeypatch, fetch):
    monkeypatch.setattr(eb, "fetch_image", fetch)
    return eb.build_email(_items(), get_settings())


def test_multipart_structure(monkeypatch):
    msg = _build(monkeypatch, lambda url: (_PNG, "image/png") if url != "BOZUK" else None)
    ctypes = [p.get_content_type() for p in msg.walk()]
    assert "text/plain" in ctypes  # düz metin alternatifi
    assert "text/html" in ctypes  # HTML alternatifi


def test_only_available_image_embedded(monkeypatch):
    msg = _build(monkeypatch, lambda url: (_PNG, "image/png") if url != "BOZUK" else None)
    images = [p for p in msg.walk() if p.get_content_type() == "image/png"]
    assert len(images) == 1  # bozuk görsel atlandı, biri gömüldü


def test_html_escaped(monkeypatch):
    msg = _build(monkeypatch, lambda url: None)  # tüm görseller başarısız
    html = next(p.get_content() for p in msg.walk() if p.get_content_type() == "text/html")
    assert "<script>alert(1)</script>" not in html  # ham geçmemeli
    assert "&lt;script&gt;" in html  # escape edilmiş olmalı


def test_no_images_still_builds(monkeypatch):
    """Hiç görsel indirilemese bile e-posta sorunsuz oluşturulmalı."""
    msg = _build(monkeypatch, lambda url: None)
    images = [p for p in msg.walk() if p.get_content_type().startswith("image/")]
    assert len(images) == 0
    html = next(p.get_content() for p in msg.walk() if p.get_content_type() == "text/html")
    assert "Görselsiz haber" in html  # içerik yine de var


def test_cid_matches_embedded_image(monkeypatch):
    msg = _build(monkeypatch, lambda url: (_PNG, "image/png") if url != "BOZUK" else None)
    img = [p for p in msg.walk() if p.get_content_type() == "image/png"][0]
    html = next(p.get_content() for p in msg.walk() if p.get_content_type() == "text/html")
    cid = img["Content-ID"].strip("<>")
    assert f"cid:{cid}" in html


def test_headers_set(monkeypatch):
    msg = _build(monkeypatch, lambda url: None)
    assert msg["To"] == "alici@ornek.com"
    assert msg["From"] == "tester@gmail.com"
    assert "Subject" in msg
