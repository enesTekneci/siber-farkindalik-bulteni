"""Gönderilen haberlerin takibi (tekrar gönderimi önleme).

Bülten periyodik çalıştığında (örn. cron ile günde bir), aynı haberin tekrar
tekrar gönderilmesini istemeyiz. Bu modül, daha önce gönderilen haberlerin
linklerini basit bir JSON dosyasında tutar.

İşletim sisteminden bağımsızlık: dosya yolu ``pathlib.Path`` ile kurulur,
böylece macOS ve Ubuntu'da aynı şekilde çalışır.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

# state.json içinde tutulacak en fazla link sayısı (dosyanın şişmemesi için)
_MAX_HISTORY = 1000


def _state_file(state_dir: Path) -> Path:
    return state_dir / "seen.json"


def load_seen_links(state_dir: Path) -> set[str]:
    """Daha önce gönderilmiş haber linklerini yükler. Dosya yoksa boş küme döner."""
    path = _state_file(state_dir)
    if not path.exists():
        return set()
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        links = data.get("links", [])
        return set(links) if isinstance(links, list) else set()
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Durum dosyası okunamadı, boş kabul ediliyor: %s", exc)
        return set()


def filter_unseen(entries: list[dict], seen: set[str]) -> list[dict]:
    """Daha önce gönderilmemiş haberleri döndürür."""
    fresh = [e for e in entries if e.get("link") not in seen]
    logger.info(
        "%d haberden %d tanesi yeni (daha önce gönderilmemiş).",
        len(entries),
        len(fresh),
    )
    return fresh


def mark_as_seen(state_dir: Path, links: list[str]) -> None:
    """Verilen linkleri 'gönderildi' olarak kaydeder.

    Klasör yoksa oluşturulur. Yazma hatası süreci çökertmez (sadece loglanır).
    """
    if not links:
        return
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        existing = load_seen_links(state_dir)
        existing.update(links)

        # En fazla _MAX_HISTORY kadar tut (en sondakiler korunur)
        trimmed = list(existing)[-_MAX_HISTORY:]

        payload = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "links": trimmed,
        }
        with _state_file(state_dir).open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

        logger.info("%d link 'gönderildi' olarak kaydedildi.", len(links))
    except OSError as exc:
        logger.warning("Durum dosyası yazılamadı: %s", exc)
