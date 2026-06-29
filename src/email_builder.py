"""HTML e-posta oluşturma modülü.

Son kullanıcıya uygun, mobil dostu ve e-posta istemcileriyle uyumlu (inline
CSS) bir bülten üretir. Her haber bir "kart" olarak gösterilir:
    - İlgi çekici başlık
    - Kategori etiketi
    - Jargonsuz özet ("bu nedir, beni nasıl etkiler")
    - (Varsa) "Ne yapmalı?" kutusu
    - Orijinal görsel (e-postaya CID ile gömülür)
    - Orijinal habere giden buton

GÖRSEL DAYANIKLILIĞI: Görsel ``image_handler.fetch_image`` ile indirilir.
İndirilemezse o haber görselsiz, sorunsuz şekilde yine de gösterilir.
Görseller dış bağlantı (<img src=http...>) yerine e-postaya gömülür (CID);
böylece istemcilerin "uzak görselleri engelle" ayarından etkilenmez.
"""

from __future__ import annotations

import html
import logging
from datetime import datetime
from email.message import EmailMessage
from email.utils import make_msgid

from .config import Settings
from .image_handler import fetch_image

logger = logging.getLogger(__name__)

# --- Renk paleti (tek yerden yönetim) ---
_PRIMARY = "#1f6feb"
_BG = "#f4f6f8"
_CARD_BG = "#ffffff"
_TEXT = "#1b1f24"
_MUTED = "#5b6675"
_BORDER = "#e3e8ee"
_ACTION_BG = "#eef6ff"


def _esc(text: str) -> str:
    """Kullanıcı/haber metnini HTML'e güvenli şekilde gömer (XSS/biçim bozulmasına karşı)."""
    return html.escape(text or "", quote=True)


def _build_item_html(item: dict, cid: str | None) -> str:
    """Tek bir haber kartının HTML'ini üretir.

    Args:
        item: ``ai_processor.curate_news`` çıktısındaki bir haber.
        cid: Görsel gömülecekse onun Content-ID'si (köşeli parantezsiz),
             görsel yoksa None.
    """
    baslik = _esc(item.get("baslik", ""))
    ozet = _esc(item.get("ozet", ""))
    kategori = _esc(item.get("kategori", "Genel"))
    ne_yapmali = _esc(item.get("ne_yapmali", ""))
    link = _esc(item.get("link", "#"))

    # Görsel bloğu (yalnızca görsel başarıyla gömülmüşse)
    image_block = ""
    if cid:
        image_block = f"""
        <tr>
          <td style="padding:0 0 16px 0;">
            <img src="cid:{cid}" alt="{baslik}" width="100%"
                 style="display:block;width:100%;max-width:600px;height:auto;border-radius:10px;border:1px solid {_BORDER};" />
          </td>
        </tr>"""

    # "Ne yapmalı?" kutusu (yalnızca model bir adım önerdiyse)
    action_block = ""
    if ne_yapmali:
        action_block = f"""
        <tr>
          <td style="padding:4px 0 14px 0;">
            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{_ACTION_BG};border-radius:8px;">
              <tr>
                <td style="padding:12px 14px;font-size:14px;color:{_TEXT};">
                  <strong>✅ Ne yapmalı?</strong> {ne_yapmali}
                </td>
              </tr>
            </table>
          </td>
        </tr>"""

    return f"""
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
           style="background:{_CARD_BG};border:1px solid {_BORDER};border-radius:14px;margin:0 0 20px 0;">
      <tr>
        <td style="padding:22px 22px 6px 22px;">
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
            <tr>
              <td>
                <span style="display:inline-block;background:{_ACTION_BG};color:{_PRIMARY};
                             font-size:12px;font-weight:600;padding:4px 10px;border-radius:999px;
                             letter-spacing:.2px;">{kategori}</span>
              </td>
            </tr>
            <tr>
              <td style="padding:12px 0 8px 0;">
                <h2 style="margin:0;font-size:20px;line-height:1.35;color:{_TEXT};">{baslik}</h2>
              </td>
            </tr>
            {image_block}
            <tr>
              <td style="padding:0 0 14px 0;font-size:15px;line-height:1.6;color:{_MUTED};">
                {ozet}
              </td>
            </tr>
            {action_block}
            <tr>
              <td style="padding:0 0 6px 0;">
                <a href="{link}" target="_blank"
                   style="display:inline-block;background:{_PRIMARY};color:#ffffff;text-decoration:none;
                          font-size:14px;font-weight:600;padding:11px 20px;border-radius:8px;">
                  Haberin tamamını oku →
                </a>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>"""


def _build_html(items: list[dict], cids: list[str | None]) -> str:
    """Tüm bültenin HTML gövdesini oluşturur."""
    today = datetime.now().strftime("%d.%m.%Y")
    cards = "".join(_build_item_html(item, cid) for item, cid in zip(items, cids))

    return f"""\
<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Siber Farkındalık Bülteni</title>
</head>
<body style="margin:0;padding:0;background:{_BG};">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{_BG};">
    <tr>
      <td align="center" style="padding:24px 12px;">
        <table role="presentation" width="600" cellpadding="0" cellspacing="0"
               style="width:600px;max-width:100%;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;">

          <!-- Başlık -->
          <tr>
            <td style="padding:0 4px 18px 4px;">
              <h1 style="margin:0;font-size:24px;color:{_TEXT};">🛡️ Siber Farkındalık Bülteni</h1>
              <p style="margin:6px 0 0 0;font-size:14px;color:{_MUTED};">
                {today} · Teknolojinizi güvenle kullanmanız için sade, anlaşılır güvenlik haberleri.
              </p>
            </td>
          </tr>

          <!-- Haberler -->
          <tr>
            <td>
              {cards}
            </td>
          </tr>

          <!-- Alt bilgi -->
          <tr>
            <td style="padding:8px 4px 0 4px;">
              <hr style="border:none;border-top:1px solid {_BORDER};margin:0 0 14px 0;" />
              <p style="margin:0;font-size:12px;line-height:1.6;color:{_MUTED};">
                Bu bülten, herkesin teknolojiyi güvenle kullanabilmesi için hazırlanan
                otomatik bir farkındalık çalışmasıdır. Amacımız korkutmak değil, bilgilendirmektir.
                Haber metinleri yapay zekâ ile sadeleştirilmiştir; ayrıntılar için her zaman
                orijinal kaynağa göz atın.
              </p>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _build_plain_text(items: list[dict]) -> str:
    """HTML görüntüleyemeyen istemciler için düz metin alternatifi."""
    lines = ["SIBER FARKINDALIK BULTENI", "=" * 30, ""]
    for i, item in enumerate(items, start=1):
        lines.append(f"{i}. [{item.get('kategori', 'Genel')}] {item.get('baslik', '')}")
        lines.append(item.get("ozet", ""))
        if item.get("ne_yapmali"):
            lines.append(f"Ne yapmali: {item['ne_yapmali']}")
        lines.append(f"Devami: {item.get('link', '')}")
        lines.append("")
    lines.append("-" * 30)
    lines.append("Amacimiz korkutmak degil, bilgilendirmektir.")
    return "\n".join(lines)


def build_email(items: list[dict], settings: Settings) -> EmailMessage:
    """Seçilmiş haberlerden tam bir e-posta nesnesi (EmailMessage) üretir.

    Görseller burada indirilir ve başarıyla indirilenler CID ile gömülür.
    Görsel indirilemezse ilgili haber görselsiz gösterilir (hata olmaz).
    """
    # 1) Her haber için görseli indirmeyi dene ve CID üret
    cids: list[str | None] = []
    embedded: list[tuple[str, bytes, str]] = []  # (cid, bytes, mime)

    for item in items:
        result = fetch_image(item.get("image_url"))
        if result is None:
            cids.append(None)
            continue
        data, mime = result
        # make_msgid '<...>' döndürür; cid referansında köşeli parantezsiz kullanılır
        raw_cid = make_msgid(domain="siber-bulten.local")
        cid_clean = raw_cid.strip("<>")
        cids.append(cid_clean)
        embedded.append((cid_clean, data, mime))

    # 2) HTML ve düz metin gövdelerini oluştur
    html_body = _build_html(items, cids)
    text_body = _build_plain_text(items)

    # 3) E-posta nesnesini kur (çok parçalı: text + html + gömülü görseller)
    msg = EmailMessage()
    today = datetime.now().strftime("%d.%m.%Y")
    msg["Subject"] = f"🛡️ Siber Farkındalık Bülteni · {today}"
    msg["From"] = settings.email_from
    msg["To"] = ", ".join(settings.email_to)

    msg.set_content(text_body)  # düz metin alternatifi
    msg.add_alternative(html_body, subtype="html")  # HTML alternatifi

    # 4) Görselleri HTML parçasına 'related' olarak ekle (CID ile eşleşir)
    html_part = msg.get_payload()[-1]  # en son eklenen alternatif = HTML
    for cid_clean, data, mime in embedded:
        try:
            maintype, subtype = mime.split("/", 1)
        except ValueError:
            maintype, subtype = "image", "jpeg"
        html_part.add_related(
            data,
            maintype=maintype,
            subtype=subtype,
            cid=f"<{cid_clean}>",
        )

    logger.info(
        "E-posta oluşturuldu: %d haber, %d görsel gömüldü.",
        len(items),
        len(embedded),
    )
    return msg
