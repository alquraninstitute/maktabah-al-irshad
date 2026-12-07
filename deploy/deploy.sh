#!/bin/bash
# Maktabah Al-Irshad — production deploy script (Hostinger VPS / any Ubuntu VPS)
#
# Run ONCE on the server as root (Ubuntu 22.04 or 24.04), AFTER:
#   1. The VPS is created (Hostinger KVM 1 or bigger, Ubuntu 24.04).
#   2. DNS: an A record for the API subdomain points at this server's IP
#      (e.g. api.emaktab.net -> <VPS-IP>), added in hPanel where
#      emaktab.net DNS lives. Wait for it to resolve before running this.
#   3. The project folder is copied to the server (from your computer):
#        rsync -av --exclude '.venv' --exclude '__pycache__' \
#          --exclude 'backend/.env' --exclude '.git' \
#          ~/workspace/maktabah-al-irshad/ root@<VPS-IP>:/home/maktabah/maktabah-al-irshad/
#      (The script creates a FRESH production .env itself — never copy the
#      dev .env from this VM. Dev secrets stay on the dev machine.)
#
# Usage:  DOMAIN=api.emaktab.net bash deploy.sh
#         (DOMAIN defaults to api.emaktab.net; ADMIN_EMAIL defaults to
#         info@emaktab.net — change both at the top if needed.)
#
# What it does: installs Python 3.12, PostgreSQL 16, nginx + certbot;
# creates the database; builds the venv; writes a production .env with
# freshly generated secrets; runs migrations + seeds the admin user;
# installs the systemd service + nginx reverse proxy; enables free
# HTTPS (Let's Encrypt); prints the admin password ONCE at the end.
# Re-running it is safe: it skips things that already exist.
set -euo pipefail

DOMAIN="${DOMAIN:-api.emaktab.net}"
ADMIN_EMAIL="${ADMIN_EMAIL:-info@emaktab.net}"
APP_USER="maktabah"
APP_DIR="/home/${APP_USER}/maktabah-al-irshad"
BACKEND_DIR="${APP_DIR}/backend"
VENV="${BACKEND_DIR}/.venv"

if [ "$(id -u)" -ne 0 ]; then
  echo "Run as root: sudo bash deploy.sh" >&2; exit 1
fi

echo "== 1/8 packages =="
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3.12 python3.12-venv python3-pip \
  postgresql-16 nginx certbot python3-certbot-nginx curl openssl > /dev/null

echo "== 2/8 app user + directories =="
id -u "$APP_USER" >/dev/null 2>&1 || useradd -m -s /bin/bash "$APP_USER"
mkdir -p "$BACKEND_DIR/uploads"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"

echo "== 3/8 PostgreSQL role + database =="
systemctl enable --now postgresql >/dev/null 2>&1 || true
if [ ! -f "$BACKEND_DIR/.env" ]; then
  DB_PASSWORD="$(openssl rand -hex 16)"
else
  # Reuse the existing DB password so a re-run does not lock the app out.
  DB_PASSWORD="$(sed -n 's/^DATABASE_URL=postgresql+psycopg:\/\/maktaba:\([^@]*\)@.*/\1/p' "$BACKEND_DIR/.env" | head -1)"
  [ -n "$DB_PASSWORD" ] || DB_PASSWORD="$(openssl rand -hex 16)"
fi
sudo -u postgres psql -tc "SELECT 1 FROM pg_roles WHERE rolname='maktaba'" | grep -q 1 \
  || sudo -u postgres psql -c "CREATE ROLE maktaba LOGIN PASSWORD '${DB_PASSWORD}';"
sudo -u postgres psql -lqt | cut -d \| -f 1 | grep -qw maktaba_al_irshad \
  || sudo -u postgres createdb -O maktaba maktaba_al_irshad

echo "== 4/8 Python venv + dependencies =="
sudo -u "$APP_USER" python3.12 -m venv "$VENV" 2>/dev/null || true
sudo -u "$APP_USER" "$VENV/bin/pip" install -q --upgrade pip
sudo -u "$APP_USER" "$VENV/bin/pip" install -q -r "$BACKEND_DIR/requirements.txt"

echo "== 5/8 production .env (fresh secrets, never copied from dev) =="
if [ ! -f "$BACKEND_DIR/.env" ]; then
  JWT_SECRET="$(openssl rand -hex 32)"
  sudo -u "$APP_USER" tee "$BACKEND_DIR/.env" > /dev/null <<EOF
DATABASE_URL=postgresql+psycopg://maktaba:${DB_PASSWORD}@localhost:5432/maktaba_al_irshad
JWT_SECRET=${JWT_SECRET}
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480
ADMIN_USERNAME=mustafa
UPLOAD_DIR=${BACKEND_DIR}/uploads
ALLOWED_ORIGINS=https://${DOMAIN}
EOF
  chmod 600 "$BACKEND_DIR/.env"
  chown "$APP_USER:$APP_USER" "$BACKEND_DIR/.env"
else
  echo "(existing .env kept; check ALLOWED_ORIGINS includes https://${DOMAIN})"
fi

echo "== 6/8 migrations + admin user =="
cd "$BACKEND_DIR"
sudo -u "$APP_USER" "$VENV/bin/python" setup.py

echo "== 7/8 systemd service =="
cp "$APP_DIR/deploy/maktabah.service" /etc/systemd/system/maktabah.service
sed -i "s|/home/maktabah/maktabah-al-irshad|${APP_DIR}|g" /etc/systemd/system/maktabah.service
systemctl daemon-reload
systemctl enable maktabah
systemctl restart maktabah
sleep 3
curl -fsS http://127.0.0.1:8000/health

echo "== 8/8 nginx + free HTTPS =="
cp "$APP_DIR/deploy/nginx-maktabah.conf" /etc/nginx/sites-available/maktabah
sed -i "s/api\.emaktab\.net/${DOMAIN}/g" /etc/nginx/sites-available/maktabah
ln -sf /etc/nginx/sites-available/maktabah /etc/nginx/sites-enabled/maktabah
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos -m "$ADMIN_EMAIL" --redirect || \
  echo "!! certbot failed — check DNS for ${DOMAIN} and re-run: certbot --nginx -d ${DOMAIN}"
curl -fsS "https://${DOMAIN}/health" && echo

echo
echo "==============================================================="
echo "DEPLOYED: https://${DOMAIN}  (admin panel: https://${DOMAIN}/admin/)"
echo "Now set the admin password — SAVE WHAT IT PRINTS, it shows once:"
echo "  sudo -u maktabah ${BACKEND_DIR}/.venv/bin/python reset_admin_password.py mustafa"
echo "Then log in at https://${DOMAIN}/admin/ and change it in Settings."
echo "Next: point the Android app at https://${DOMAIN} (assets/js/api.js),"
echo "set usesCleartextTraffic=false, rebuild the APK."
echo "==============================================================="
