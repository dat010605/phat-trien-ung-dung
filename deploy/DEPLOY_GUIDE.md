# DevSecOps Multi-Agent — Hướng dẫn Deploy VPS

## Yêu cầu

- VPS Ubuntu 22.04 hoặc Debian 12 (tối thiểu 1 CPU, 1GB RAM)
- Tên miền đã mua, trỏ **A record** về IP của VPS
- SSH access vào VPS

---

## Bước 1 — Mua VPS & tên miền

**VPS giá rẻ (khuyến nghị):**
| Nhà cung cấp | Gói | Giá | Link |
|---|---|---|---|
| DigitalOcean | 1 CPU / 1GB RAM | $6/tháng | droplets |
| Vultr | 1 CPU / 1GB RAM | $6/tháng | |
| Contabo | 4 CPU / 4GB RAM | €5/tháng | rất mạnh |
| Hostinger VPS | 1 CPU / 1GB RAM | ~79k VNĐ/tháng | có tiếng Việt |

**Tên miền:**
- `.com` ~ $10-12/năm tại Namecheap / GoDaddy
- `.vn` ~ 300k VNĐ/năm tại VNPT / Mắt Bão

---

## Bước 2 — Trỏ DNS

Vào trang quản lý domain, thêm **A record**:
```
Type: A
Host: @          → trỏ về IP VPS
Host: www        → trỏ về IP VPS
TTL: 300
```
Chờ 5-30 phút để DNS lan truyền.

---

## Bước 3 — Upload code lên VPS

**Cách 1: Dùng Git (khuyến nghị)**
```bash
# SSH vào VPS
ssh ubuntu@YOUR_VPS_IP

# Clone repo
git clone https://github.com/your-username/devsecops-multiagent.git
cd devsecops-multiagent
```

**Cách 2: Upload bằng SCP (từ máy Windows)**
```powershell
# Chạy trên máy local
scp -r "d:\phát triển ứng dụng\devsecops-multiagent" ubuntu@YOUR_VPS_IP:~/
```

---

## Bước 4 — Chạy Deploy Script

```bash
# SSH vào VPS
ssh ubuntu@YOUR_VPS_IP
cd devsecops-multiagent

# Cấp quyền thực thi
chmod +x deploy/deploy.sh

# Chạy deploy (thay yourdomain.com bằng domain thật)
bash deploy/deploy.sh yourdomain.com
```

Script sẽ tự động:
1. ✅ Cài Python, Nginx, Certbot
2. ✅ Tạo virtual environment & cài thư viện
3. ✅ Tạo file `.env` (bạn điền API key)
4. ✅ Tạo systemd service (tự start khi reboot)
5. ✅ Cấu hình Nginx reverse proxy
6. ✅ Cài SSL Let's Encrypt (HTTPS miễn phí)

---

## Bước 5 — Điền API Key

```bash
nano /home/ubuntu/devsecops-multiagent/.env
```

Điền vào:
```ini
GEMINI_API_KEY=AIza...your_key
GITHUB_TOKEN=ghp_...your_token
MOCK_MODE=false
```

Sau đó restart service:
```bash
sudo systemctl restart devsecops
```

---

## Kết quả

```
https://yourdomain.com        → Dashboard
https://yourdomain.com/docs   → Swagger API
https://yourdomain.com/health → Health check
```

---

## Lệnh quản lý thường dùng

```bash
# Xem trạng thái
sudo systemctl status devsecops

# Xem log realtime
sudo journalctl -u devsecops -f

# Restart app
sudo systemctl restart devsecops

# Reload nginx
sudo nginx -t && sudo systemctl reload nginx

# Cập nhật code mới
cd ~/devsecops-multiagent
git pull
sudo systemctl restart devsecops
```
