"""Siber Farkindalik Bulteni - kaynak paketi.

Modüller:
    config         -> ortam değişkenleri ve ayarlar
    prompts        -> Gemini için sistem talimatı
    rss_collector  -> RSS feed okuma
    ai_processor   -> Gemini ile haber seçme/sadeleştirme
    image_handler  -> görsel indirme (hata toleranslı)
    email_builder  -> HTML e-posta oluşturma
    email_sender   -> SMTP ile gönderim
    state          -> daha önce gönderilen haberlerin takibi
"""

__version__ = "1.0.0"
