#!/bin/bash
# Hatada hemen dur, tanimsiz degisken kullanma, pipe'da hata varsa raporla
set -euo pipefail

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Siber Farkindalik Bulteni — Ubuntu/Linux Setup
#  Projeyi sistemde otomatik kurar:
#    Python venv + sistem kullanicisi + systemd timer
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# Proje sabitleri
INSTALL_DIR="/opt/siber-bulten"        # Kurulum hedefi
SERVICE_NAME="siber-bulten"            # systemd unit adi
SERVICE_USER="siberbulten"             # Yetkisiz servis kullanicisi
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"  # Bu scriptin bulundugu klasor

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Siber Farkindalik Bulteni — Ubuntu Setup"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Root kontrolu — systemd ve /opt yazma yetkisi gerekli
if [ "$(id -u)" -ne 0 ]; then
    echo ""
    echo "  HATA: Bu script root olarak calistirilmali."
    echo "  Kullanim: sudo bash setup.sh"
    exit 1
fi

# ── 1. Sistem bagimliliklar ──────────────────────────
echo ""
echo "[1/7] Sistem paketleri kuruluyor..."
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip git > /dev/null
echo "  ✓ python3, python3-venv, git kuruldu"

# Python >= 3.10 kontrolu (type hint sozdizimi icin)
PY_VER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")' 2>/dev/null)
PY_MAJOR=$(echo "$PY_VER" | cut -d. -f1)
PY_MINOR=$(echo "$PY_VER" | cut -d. -f2)
if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 10 ]; }; then
    echo "  ✗ HATA: Python >= 3.10 gerekli (mevcut: $PY_VER)"
    exit 1
fi
echo "  ✓ Python $PY_VER (>= 3.10 gereksinimi karsilandi)"

# ── 2. Servis kullanicisi ────────────────────────────
echo ""
echo "[2/7] Servis kullanicisi olusturuluyor..."
if id "${SERVICE_USER}" &>/dev/null; then
    echo "  ✓ '${SERVICE_USER}' kullanicisi zaten mevcut"
else
    useradd --system --no-create-home --shell /usr/sbin/nologin "${SERVICE_USER}"
    echo "  ✓ '${SERVICE_USER}' sistem kullanicisi olusturuldu"
fi

# ── 3. Proje dosyalari ──────────────────────────────
echo ""
echo "[3/7] Proje dosyalari kopyalaniyor..."
# Klasorler: ana dizin + state/ (gonderilen haber kaydi icin yazilabilir)
mkdir -p "${INSTALL_DIR}/state"

# Moduler yapi: ana script, src/ paketi ve bagimlilik listesi
cp "${SCRIPT_DIR}/main.py"          "${INSTALL_DIR}/"
cp "${SCRIPT_DIR}/requirements.txt" "${INSTALL_DIR}/"
# src/ paketini bastan temiz kopyala (__pycache__ tasinmasin)
rm -rf "${INSTALL_DIR}/src"
cp -r "${SCRIPT_DIR}/src" "${INSTALL_DIR}/src"
find "${INSTALL_DIR}/src" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

# .env yoksa ornekten olustur (kullanici elle dolduracak)
if [ ! -f "${INSTALL_DIR}/.env" ]; then
    cp "${SCRIPT_DIR}/.env.example" "${INSTALL_DIR}/.env"
    echo ""
    echo "  ⚠  .env dosyasi olusturuldu — DUZENLEMENIZ GEREKIYOR:"
    echo "       sudo nano ${INSTALL_DIR}/.env"
    echo "     Gerekli: GEMINI_API_KEY, SMTP_USER, SMTP_PASSWORD, EMAIL_TO"
else
    echo "  ✓ .env zaten mevcut — uzerine yazilmadi"
fi
echo "  ✓ Dosyalar ${INSTALL_DIR}/ altina kopyalandi"

# ── 4. Python sanal ortami ───────────────────────────
echo ""
echo "[4/7] Python sanal ortami olusturuluyor..."
python3 -m venv "${INSTALL_DIR}/venv"
"${INSTALL_DIR}/venv/bin/pip" install --quiet --upgrade pip
"${INSTALL_DIR}/venv/bin/pip" install --quiet -r "${INSTALL_DIR}/requirements.txt"
echo "  ✓ venv olusturuldu ve bagimliliklar yuklendi"

# ── 5. Dosya izinleri ────────────────────────────────
echo ""
echo "[5/7] Guvenli dosya izinleri ayarlaniyor..."
chown -R "${SERVICE_USER}:${SERVICE_USER}" "${INSTALL_DIR}"
# .env API key/SMTP sifresi icerir — sadece servis kullanicisi okuyabilir
chmod 600 "${INSTALL_DIR}/.env"
# state/ klasorune servis kullanicisi yazabilmeli
chmod 750 "${INSTALL_DIR}/state"
echo "  ✓ .env → 600, state → 750, sahip → ${SERVICE_USER}"

# ── 6. Systemd dosyalari ────────────────────────────
echo ""
echo "[6/7] Systemd service ve timer kuruluyor..."
cp "${SCRIPT_DIR}/${SERVICE_NAME}.service" /etc/systemd/system/
cp "${SCRIPT_DIR}/${SERVICE_NAME}.timer"   /etc/systemd/system/
chmod 644 "/etc/systemd/system/${SERVICE_NAME}.service"
chmod 644 "/etc/systemd/system/${SERVICE_NAME}.timer"
systemctl daemon-reload
echo "  ✓ Unit dosyalari /etc/systemd/system/ altina kuruldu"

# ── 7. Timer etkinlestirme ───────────────────────────
echo ""
echo "[7/7] Timer etkinlestiriliyor..."
systemctl enable "${SERVICE_NAME}.timer"
systemctl start  "${SERVICE_NAME}.timer"
echo "  ✓ Timer etkin ve calisiyor"

# ── Ozet ─────────────────────────────────────────────
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Kurulum tamamlandi!"
echo ""
echo "  Zamanlama : Her gun saat 09:00 (sunucu saat dilimine gore)"
echo "  Proje     : ${INSTALL_DIR}/"
echo ""
echo "  Komutlar:"
echo "    Hemen calistir : sudo systemctl start ${SERVICE_NAME}.service"
echo "    Durum kontrol  : sudo systemctl status ${SERVICE_NAME}.timer"
echo "    Log takibi     : sudo journalctl -u ${SERVICE_NAME}.service -f"
echo "    Sonraki calisma: systemctl list-timers | grep ${SERVICE_NAME}"
echo "    Durdur         : sudo systemctl stop ${SERVICE_NAME}.timer"
echo ""

# .env hala ornek mi? Uyar
if grep -q "buraya_gemini_api_anahtariniz" "${INSTALL_DIR}/.env" 2>/dev/null; then
    echo "  ⚠  ONEMLI: .env dosyasini duzenleyin -> sudo nano ${INSTALL_DIR}/.env"
    echo ""
fi

# Timezone uyarisi — UTC sunucuda 09:00 != Istanbul 09:00
CURRENT_TZ=$(timedatectl show --property=Timezone --value 2>/dev/null || echo "bilinmiyor")
if [ "$CURRENT_TZ" = "Etc/UTC" ] || [ "$CURRENT_TZ" = "UTC" ]; then
    echo "  ⚠  TIMEZONE: Sistem UTC'de — timer 09:00 UTC'de calisir."
    echo "     Turkiye saati icin: sudo timedatectl set-timezone Europe/Istanbul"
    echo ""
fi
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
