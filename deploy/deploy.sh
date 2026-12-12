#!/bin/bash
# ==============================================================================
#  DevSecOps Multi-Agent System — VPS Deploy Script
#  Chạy lệnh này trên VPS Ubuntu 22.04 / Debian 12
#  Cách dùng: bash deploy.sh yourdomain.com
# ==============================================================================

set -e  # Dừng ngay nếu có lỗi

DOMAIN=${1:-"yourdomain.com"}
APP_DIR="/home/ubuntu/devsecops-multiagent"
SERVICE_NAME="devsecops"

echo ""
echo "============================================================"
echo "  DevSecOps Multi-Agent — VPS Deploy"
echo "  Domain: $DOMAIN"
echo "============================================================"
echo ""

# ── BƯỚC 1: Cập nhật hệ thống & cài gói cần thiết ──────────────
echo "[1/7] Cập nhật hệ thống..."
sudo apt-get update -qq
sudo apt-get install -y -qq \
    python3 python3-pip python3-venv \
    nginx \
    certbot python3-certbot-nginx \
    git curl wget

echo "✅ Hệ thống đã cập nhật"

# ── BƯỚC 2: Clone hoặc pull code ────────────────────────────────
echo "[2/7] Lấy code dự án..."
if [ -d "$APP_DIR" ]; then
    echo "    → Đã có code, đang pull bản mới nhất..."
    cd "$APP_DIR"
    git pull
else
    echo "    → Clone repo về VPS..."
    # Đổi URL repo của bạn vào đây:
    git clone https://github.com/your-username/devsecops-multiagent.git "$APP_DIR"
    cd "$APP_DIR"
fi

echo "✅ Code đã sẵn sàng"

# ── BƯỚC 3: Tạo Virtual Environment & cài thư viện ─────────────
echo "[3/7] Cài đặt Python dependencies..."
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip -q
pip install -r backend/requirements.txt -q
echo "✅ Thư viện đã cài xong"

# ── BƯỚC 4: Tạo file .env ───────────────────────────────────────
echo "[4/7] Cấu hình môi trường..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo ""
    echo "⚠️  File .env đã được tạo. VUI LÒNG ĐIỀN vào:"
    echo "    GEMINI_API_KEY=your_key"
    echo "    GITHUB_TOKEN=your_token"
    echo ""
    echo "    Chạy lệnh: nano $APP_DIR/.env"
    echo "    Sau đó nhấn Ctrl+X để lưu và chạy lại script này."
    echo ""
    read -p "Nhấn ENTER để tiếp tục sau khi đã điền .env..."
fi
echo "✅ File .env đã sẵn sàng"

# ── BƯỚC 5: Cấu hình systemd service ───────────────────────────
echo "[5/7] Cài đặt systemd service..."
sudo cp deploy/devsecops.service /etc/systemd/system/${SERVICE_NAME}.service

# Tự động thay username thực tế
CURRENT_USER=$(whoami)
sudo sed -i "s/ubuntu/$CURRENT_USER/g" /etc/systemd/system/${SERVICE_NAME}.service

sudo systemctl daemon-reload
sudo systemctl enable $SERVICE_NAME
sudo systemctl restart $SERVICE_NAME

echo "✅ Service đã chạy"
sudo systemctl status $SERVICE_NAME --no-pager -l | head -20

# ── BƯỚC 6: Cấu hình Nginx ──────────────────────────────────────
echo "[6/7] Cấu hình Nginx..."
sudo cp deploy/nginx.conf /etc/nginx/sites-available/$SERVICE_NAME
sudo sed -i "s/yourdomain.com/$DOMAIN/g" /etc/nginx/sites-available/$SERVICE_NAME

# Xóa default site nếu có
sudo rm -f /etc/nginx/sites-enabled/default

# Kích hoạt site
sudo ln -sf /etc/nginx/sites-available/$SERVICE_NAME \
            /etc/nginx/sites-enabled/$SERVICE_NAME

sudo nginx -t && sudo systemctl reload nginx
echo "✅ Nginx đã cấu hình xong"

# ── BƯỚC 7: Cài SSL với Let's Encrypt ──────────────────────────
echo "[7/7] Cài chứng chỉ SSL (HTTPS)..."
echo ""
echo "    Đảm bảo domain $DOMAIN đã trỏ về IP VPS này trước!"
read -p "    Domain đã trỏ đúng chưa? (y/n): " confirm

if [ "$confirm" = "y" ] || [ "$confirm" = "Y" ]; then
    sudo certbot --nginx -d "$DOMAIN" -d "www.$DOMAIN" \
        --non-interactive --agree-tos -m "admin@$DOMAIN"
    echo "✅ SSL đã cài đặt thành công!"
else
    echo "⏭️  Bỏ qua SSL - chạy thủ công sau:"
    echo "    sudo certbot --nginx -d $DOMAIN -d www.$DOMAIN"
fi

# ── Hoàn thành ─────────────────────────────────────────────────
echo ""
echo "============================================================"
echo "  ✅ DEPLOY HOÀN THÀNH!"
echo ""
echo "  🌐 Dashboard : https://$DOMAIN"
echo "  📚 API Docs  : https://$DOMAIN/docs"
echo "  ❤️  Health   : https://$DOMAIN/health"
echo ""
echo "  Lệnh kiểm tra:"
echo "    sudo systemctl status $SERVICE_NAME"
echo "    sudo journalctl -u $SERVICE_NAME -f    (xem log realtime)"
echo "    sudo nginx -t                           (kiểm tra nginx)"
echo "============================================================"
