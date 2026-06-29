"""SMTP ile e-posta gönderme modülü (Gmail uyumlu).

Gmail için STARTTLS (port 587) kullanır. Şifre olarak normal Gmail şifresi
değil, "Uygulama Şifresi" (App Password) beklenir.

Herhangi bir SMTP hatasında program çökmez; hata loglanır ve False döner.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

from .config import Settings

logger = logging.getLogger(__name__)

# Bağlantı zaman aşımı (saniye)
_SMTP_TIMEOUT = 30


def send_email(msg: EmailMessage, settings: Settings) -> bool:
    """Hazır bir EmailMessage'ı SMTP üzerinden gönderir.

    Returns:
        Gönderim başarılıysa True, aksi halde False (istisna yükseltmez).
    """
    context = ssl.create_default_context()

    try:
        logger.info(
            "SMTP bağlantısı kuruluyor: %s:%s", settings.smtp_host, settings.smtp_port
        )
        with smtplib.SMTP(
            settings.smtp_host, settings.smtp_port, timeout=_SMTP_TIMEOUT
        ) as server:
            server.ehlo()
            server.starttls(context=context)  # bağlantıyı şifrele
            server.ehlo()
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)

        logger.info(
            "E-posta başarıyla gönderildi -> %s", ", ".join(settings.email_to)
        )
        return True

    except smtplib.SMTPAuthenticationError:
        logger.error(
            "SMTP kimlik doğrulama hatası. Gmail için 2 Adımlı Doğrulamanın açık "
            "ve SMTP_PASSWORD değerinin bir 'Uygulama Şifresi' olduğundan emin olun."
        )
    except smtplib.SMTPException as exc:
        logger.error("SMTP hatası: %s", exc)
    except (OSError, ssl.SSLError) as exc:
        logger.error("Bağlantı/ağ hatası: %s", exc)
    except Exception as exc:  # noqa: BLE001 - beklenmedik hata da süreci çökertmesin
        logger.error("E-posta gönderiminde beklenmedik hata: %s", exc)

    return False
