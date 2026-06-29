"""Siber Farkındalık Bülteni - ana giriş noktası (orkestrasyon).

İş akışı:
    1) Ayarları yükle (.env)
    2) RSS kaynaklarından haberleri topla
    3) Daha önce gönderilenleri ele (tekrarı önle)
    4) Gemini ile son kullanıcıya uygun haberleri seç ve sadeleştir
    5) Görselleri gömerek HTML e-posta oluştur
    6) SMTP ile gönder
    7) Gönderilenleri 'görüldü' olarak kaydet

Bu dosya yalnızca akışı yönetir; iş mantığı ``src`` altındaki modüllerdedir.

Çalıştırma:
    python main.py            # gerçek gönderim
    python main.py --dry-run  # e-postayı .html olarak kaydet, GÖNDERME
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from src.ai_processor import curate_news
from src.config import Settings, get_settings
from src.email_builder import build_email
from src.email_sender import send_email
from src.rss_collector import collect_entries
from src.state import filter_unseen, load_seen_links, mark_as_seen


def setup_logging(level: str) -> None:
    """Konsola yazan, işletim sisteminden bağımsız basit bir log düzeni kurar."""
    logging.basicConfig(
        level=getattr(logging, level, logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Son kullanıcılar için sade siber güvenlik farkındalık bülteni."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="E-posta göndermez; oluşturulan HTML'i 'output/onizleme.html' olarak kaydeder.",
    )
    return parser.parse_args()


def _save_preview(msg, base_dir: Path) -> None:
    """--dry-run modunda HTML gövdesini diske kaydeder (test/önizleme için)."""
    output_dir = base_dir / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    preview_path = output_dir / "onizleme.html"

    # Çok parçalı mesajdan HTML gövdesini çek
    html_content = ""
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            html_content = part.get_content()
            break

    preview_path.write_text(html_content, encoding="utf-8")
    logging.getLogger("main").info("Önizleme kaydedildi: %s", preview_path)


def run(settings: Settings, dry_run: bool = False) -> int:
    """Tüm akışı çalıştırır. Çıkış kodu döndürür (0 = başarı)."""
    log = logging.getLogger("main")

    # 1) RSS topla
    entries = collect_entries(settings.rss_feeds, settings.lookback_hours)
    if not entries:
        log.warning("Hiç haber bulunamadı. Çıkılıyor.")
        return 0

    # 2) Daha önce gönderilenleri ele
    seen = load_seen_links(settings.state_dir)
    entries = filter_unseen(entries, seen)
    if not entries:
        log.info("Yeni haber yok (hepsi daha önce gönderilmiş). Çıkılıyor.")
        return 0

    # 3) Gemini ile seç + sadeleştir
    curated = curate_news(entries, settings)
    if not curated:
        log.warning("Gemini, gönderilmeye uygun haber seçmedi. Çıkılıyor.")
        return 0

    # 4) E-postayı oluştur (görseller burada güvenle gömülür)
    msg = build_email(curated, settings)

    # 5) Gönder ya da önizle
    if dry_run:
        _save_preview(msg, settings.base_dir)
        log.info("--dry-run: e-posta GÖNDERİLMEDİ.")
        return 0

    success = send_email(msg, settings)
    if not success:
        log.error("E-posta gönderilemedi. Haberler 'görüldü' olarak işaretlenmeyecek.")
        return 1

    # 6) Başarılı gönderim sonrası 'görüldü' kaydı (tekrarı önler)
    mark_as_seen(settings.state_dir, [item["link"] for item in curated])
    log.info("Bülten başarıyla tamamlandı.")
    return 0


def main() -> int:
    args = parse_args()
    try:
        settings = get_settings()
    except ValueError as exc:
        # Yapılandırma hatası: anlaşılır mesaj ver ve çık
        print(f"[YAPILANDIRMA HATASI] {exc}", file=sys.stderr)
        return 2

    setup_logging(settings.log_level)
    logging.getLogger("main").info("Siber Farkındalık Bülteni başlatılıyor...")

    try:
        return run(settings, dry_run=args.dry_run)
    except Exception as exc:  # noqa: BLE001 - en üst seviyede son güvenlik ağı
        logging.getLogger("main").exception("Beklenmedik genel hata: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
