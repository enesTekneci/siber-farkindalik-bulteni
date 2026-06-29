# Katkı Rehberi

Katkılarınız memnuniyetle karşılanır! 🎉 Yeni RSS kaynakları, dil/üslup
iyileştirmeleri, e-posta şablonu geliştirmeleri ve hata düzeltmeleri için
katkıda bulunabilirsiniz.

## Geliştirme ortamı

```bash
git clone https://github.com/enesTekneci/siber-farkindalik-bulteni.git
cd siber-farkindalik-bulteni

python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate

pip install -r requirements-dev.txt  # üretim + test bağımlılıkları
cp .env.example .env                 # kendi anahtarlarınızı girin
```

## Testleri çalıştırma

Testler ağ veya gerçek API anahtarı gerektirmez (hepsi izole/çevrimdışıdır):

```bash
python -m pytest -q
```

E-posta gönderimini denemeden tüm akışı görmek için:

```bash
python main.py --dry-run   # output/onizleme.html üretir, mail GÖNDERMEZ
```

## Pull request açarken

1. `main`'den yeni bir dal oluşturun: `git checkout -b ozellik/aciklama`.
2. Değişikliğinizi yapın; mümkünse ilgili testi ekleyin/güncelleyin.
3. `python -m pytest -q` ve `python -m py_compile main.py src/*.py` geçmeli.
4. Açıklayıcı bir commit mesajı yazın ve PR açın.

## Kod standartları

- **Gizli bilgi koda gömülmez** — her şey `.env` üzerinden okunur.
- Dış çağrılar (RSS, API, SMTP, görsel) `try/except` ile sarılır; tek bir hata
  tüm akışı durdurmamalıdır.
- Yollar `pathlib` ile kurulur (macOS + Linux uyumu).
- Türkçe, açıklayıcı yorumlar tercih edilir.

## Güvenlik

Bir güvenlik açığı bulursanız, lütfen herkese açık issue açmak yerine doğrudan
depo sahibiyle iletişime geçin.
