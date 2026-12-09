# WorkPulse — Single-VPS Production Deploy (4 GB RAM + 4 GB Swap)

Chạy **Full 100% tính năng WorkPulse** trên 1 VPS Ubuntu (2 vCPU / 4 GB RAM / 60 GB SSD) với **HTTPS miễn phí tự động** (Caddy + Let's Encrypt).

## 1. Chuẩn bị VPS (chạy 1 lần sau khi tạo VPS)

```bash
ssh root@<YOUR_VPS_IP>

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

Truyền `APP_DOMAIN` và `S3_DOMAIN` bắt buộc ở lần chạy đầu tiên (trỏ DNS về IP VPS, hoặc dùng `sslip.io` dạng `workpulse.<ip-with-dashes>.sslip.io` và `s3.<ip-with-dashes>.sslip.io`):

```bash
git clone https://github.com/KenKidz/work-pulse.git /opt/work-pulse
cd /opt/work-pulse
APP_DOMAIN=workpulse.yourdomain.com S3_DOMAIN=s3.yourdomain.com bash ops/deploy/vps/deploy.sh
```

Script `deploy.sh` sẽ tự động:
1. Sinh file `ops/deploy/vps/.env` (mode `600`, không commit lên Git) với mật khẩu ngẫu nhiên an toàn cho PostgreSQL, ClickHouse, MinIO và kiểm tra tất cả biến bắt buộc không còn placeholder (`CHANGE_ME_*`, `*.example.com`, `workpulse`):
   - App + API + WebSocket: `https://<APP_DOMAIN>`
   - MinIO S3 (upload/download tài liệu): `https://<S3_DOMAIN>`
2. Build tuần tự `workpulse-api:prod` và `workpulse-web:prod` (nhúng sẵn `NEXT_PUBLIC_API_URL=https://<APP_DOMAIN>`).
3. Khởi động hạ tầng (`postgres`, `redis`, `kafka`, `clickhouse`, `minio`, `kafka-connect`) đã ép giới hạn RAM.
4. Tạo bucket MinIO, chạy Alembic migration, đăng ký Debezium CDC connector.
5. Khởi động `api`, `web`, 5 workers (`relay`, `realtime`, `notifications`, `payroll`, `cdc-sink`), `caddy` và tự kiểm tra HTTPS (`/healthz`, `/readyz`, `/login`).

> **Dữ liệu demo (chỉ bật tường minh cho môi trường thử nghiệm):** Mặc định `deploy.sh` **không** nạp tài khoản demo (`admin@workpulse.test` / `workpulse-dev`) lên Internet công khai. Chỉ truyền `VPS_SEED_DEMO=1` nếu đây là bản demo có kiểm soát:
> ```bash
> VPS_SEED_DEMO=1 APP_DOMAIN=workpulse.yourdomain.com S3_DOMAIN=s3.yourdomain.com bash ops/deploy/vps/deploy.sh
> ```

## 3. Tự động CI/CD qua nhánh `production` (Build trên GitHub Actions + GHCR)

Repo tách biệt 2 luồng workflow:
- **`.github/workflows/ci.yml`** (chạy trên PR và `push` vào `main`): chỉ chạy 4 gate kiểm thử (`check-api`, `check-web`, `check-e2e`, `check-load`), **không** build hay deploy lên VPS.
- **`.github/workflows/cd-production.yml`** (chạy khi `push` vào nhánh `production`): chạy lại toàn bộ 4 gate → build & đẩy `workpulse-api:sha-<short>` và `workpulse-web:sha-<short>` (đã nhúng `NEXT_PUBLIC_API_URL=https://<APP_DOMAIN>`) lên GHCR → SSH vào VPS kéo image về và chạy `VPS_SKIP_BUILD=1 bash ops/deploy/vps/deploy.sh` (VPS không tốn RAM build).

### 3.1. Tạo SSH Deploy Key (làm 1 lần)

Trên máy cá nhân (hoặc VPS):
```bash
ssh-keygen -t ed25519 -C "github-actions-workpulse" -f ~/.ssh/workpulse_deploy -N ""
```
Thêm nội dung `~/.ssh/workpulse_deploy.pub` vào `~/.ssh/authorized_keys` của user deploy trên VPS.

### 3.2. Khai báo Variables & Secrets trên GitHub

1. **Repository Variables** (*Settings → Secrets and variables → Actions → Variables*):
   - `APP_DOMAIN` *(bắt buộc)*: hostname production trùng khớp `APP_DOMAIN` trong `ops/deploy/vps/.env` (ví dụ `workpulse.yourdomain.com`, **không** có `https://`).
   - `VPS_APP_DIR` *(tuỳ chọn, mặc định `/opt/work-pulse`)*: thư mục repo trên VPS.
2. **Environment `production`** (*Settings → Environments → New environment → `production`* → thêm **Environment secrets**):
   - `VPS_HOST`: IP hoặc domain của VPS.
   - `VPS_USER`: user SSH (ví dụ `root` hoặc `deploy`).
   - `VPS_SSH_KEY`: toàn bộ nội dung private key `~/.ssh/workpulse_deploy`.
   - `VPS_PORT` *(tuỳ chọn, mặc định `22`)*: cổng SSH.
   - `VPS_SSH_KNOWN_HOSTS` *(tuỳ chọn, khuyến nghị)*: output của `ssh-keyscan -p <PORT> <VPS_HOST>` để bật `StrictHostKeyChecking=yes`.

*(Không cần tạo PAT riêng cho GHCR — job `deploy-vps` dùng `GITHUB_TOKEN` quyền `packages: read`, truyền qua stdin và tự `docker logout ghcr.io` ngay sau khi hoàn tất.)*

### 3.3. Quy trình phát hành & Rollback

- **Tạo nhánh `production` lần đầu:**
  ```bash
  git checkout -b production main
  git push -u origin production
  ```
- **Phát hành bản mới:** mở PR từ `main` → `production` (hoặc merge `main` vào `production` rồi push). Khi CI xanh, VPS sẽ tự kéo image mới, chạy migration, restart container và kiểm tra HTTPS.
- **Rollback nhanh (không cần rebuild):** vào tab **Actions → CD Production → Run workflow**, chọn nhánh **`production`**, nhập `rollback_tag` là tag `sha-<short>` cũ trên GHCR rồi bấm **Run workflow**. *(Lưu ý: nếu bản mới đã chạy Alembic migration thay đổi schema không tương thích ngược, cần xử lý downgrade DB trước khi rollback code.)*

## 4. Cập nhật thủ công trên VPS (nếu không dùng CD)

```bash
cd /opt/work-pulse
git pull
bash ops/deploy/vps/deploy.sh
```

`deploy.sh` là **idempotent**: nó giữ nguyên mật khẩu trong `ops/deploy/vps/.env` và volume dữ liệu, chỉ rebuild image, chạy migration mới (nếu có) và khởi động lại app.

## 5. Lệnh kiểm tra nhanh trên VPS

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
