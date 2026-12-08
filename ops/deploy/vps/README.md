# WorkPulse — Single-VPS Production Deploy (CloudFly 4 GB RAM + 4 GB Swap)

Chạy **Full 100% tính năng WorkPulse** trên 1 VPS Ubuntu (2 vCPU / 4 GB RAM / 60 GB SSD) với **HTTPS miễn phí tự động** (Caddy + Let's Encrypt + `sslip.io`).

## 1. Chuẩn bị VPS (chạy 1 lần sau khi tạo VPS)

```bash
ssh root@103.82.20.221

# Đổi mật khẩu root ngay nếu chưa đổi
passwd

# Tạo 4 GB Swap (bắt buộc cho gói 4 GB RAM)
fallocate -l 4G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab

# Chỉ mở 3 cổng: SSH (22), HTTP (80), HTTPS (443)
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

# Cài Docker + Git + curl
apt-get update && apt-get install -y git curl ca-certificates
curl -fsSL https://get.docker.com | sh
# (Nếu script trên chưa hỗ trợ Ubuntu 26.04, dùng thay thế:)
# apt-get install -y docker.io docker-compose-v2
```

## 2. Clone repo và chạy 1 lệnh deploy

```bash
git clone https://github.com/KenKidz/work-pulse.git /opt/work-pulse
cd /opt/work-pulse
bash ops/deploy/vps/deploy.sh
```

Script `deploy.sh` sẽ tự động:
1. Sinh file `ops/deploy/vps/.env` (mode `600`, không commit lên Git) với mật khẩu ngẫu nhiên an toàn cho PostgreSQL, ClickHouse, MinIO và domain mặc định:
   - App + API + WebSocket: `https://workpulse.103-82-20-221.sslip.io`
   - MinIO S3 (upload/download tài liệu): `https://s3.103-82-20-221.sslip.io`
2. Build tuần tự `workpulse-api:prod` và `workpulse-web:prod` (nhúng sẵn `NEXT_PUBLIC_API_URL=https://workpulse.103-82-20-221.sslip.io`).
3. Khởi động hạ tầng (`postgres`, `redis`, `kafka`, `clickhouse`, `minio`, `kafka-connect`) đã ép giới hạn RAM.
4. Tạo bucket MinIO, chạy Alembic migration, nạp dữ liệu demo (`database/postgres/seeds/*.sql`), đăng ký Debezium CDC connector.
5. Khởi động `api`, `web`, 5 workers (`relay`, `realtime`, `notifications`, `payroll`, `cdc-sink`), `caddy` và tự kiểm tra HTTPS (`/healthz`, `/readyz`, `/login`).

> **Đổi IP hoặc dùng tên miền riêng:** Trước lần chạy đầu tiên, truyền biến môi trường:
> ```bash
> APP_DOMAIN=workpulse.yourdomain.com S3_DOMAIN=s3.yourdomain.com bash ops/deploy/vps/deploy.sh
> ```

## 3. Cập nhật code sau khi push commit mới

```bash
cd /opt/work-pulse
git pull
bash ops/deploy/vps/deploy.sh
```

`deploy.sh` là **idempotent**: nó giữ nguyên mật khẩu trong `ops/deploy/vps/.env` và volume dữ liệu, chỉ rebuild image, chạy migration mới (nếu có) và khởi động lại app.

## 4. Lệnh kiểm tra nhanh trên VPS

```bash
# Xem trạng thái tất cả 14 container
docker compose -p workpulse-prod --env-file ops/deploy/vps/.env -f ops/deploy/vps/docker-compose.prod.yml ps

# Xem mức tiêu thụ RAM/CPU từng container
docker stats --no-stream

# Xem log API / worker / Caddy
docker compose -p workpulse-prod --env-file ops/deploy/vps/.env -f ops/deploy/vps/docker-compose.prod.yml logs -f api caddy

# Dừng toàn bộ (giữ nguyên dữ liệu)
docker compose -p workpulse-prod --env-file ops/deploy/vps/.env -f ops/deploy/vps/docker-compose.prod.yml down
```
