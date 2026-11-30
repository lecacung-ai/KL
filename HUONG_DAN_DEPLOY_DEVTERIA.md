# Cẩm Nang Triển Khai Tự Động (CI/CD) Chuẩn Phong Cách Devteria Cho FinAI

> **Phong cách Devteria (Kênh lập trình Devteria):**
> Thay vì cài đặt Runner nặng nhọc hoặc biên dịch (build) mã nguồn trực tiếp trên máy chủ VPS làm nghẽn RAM/CPU, hệ thống sử dụng **GitHub-hosted Runner** để tự động build Docker Image, đẩy lên **Docker Hub**, sau đó dùng SSH (`appleboy/ssh-action`) điều khiển VPS chỉ việc kéo (pull) image về và chạy `docker compose up -d`. Quy trình này diễn ra hoàn toàn tự động chỉ với một lệnh `git push`.

---

## 1. Sơ Đồ Kiến Trúc Luồng CI/CD (Devteria Pipeline)

```mermaid
flowchart TD
    A["Developer (Git Push main/master)"] --> B["GitHub Actions Runner (ubuntu-latest)"]
    
    subgraph Build_Stage["Giai đoạn 1: Build & Package (Miễn phí trên GitHub)"]
        B --> C["Checkout Code"]
        C --> D["Multi-stage Docker Build (Bun Frontend + Python Backend)"]
        D --> E["Push Image lên Docker Hub (:latest & :sha)"]
    end
    
    subgraph Deploy_Stage["Giai đoạn 2: Deploy qua SSH (appleboy/ssh-action)"]
        E --> F["Kết nối SSH tới Cloud VPS"]
        F --> G["cd /home/ubuntu/finai"]
        G --> H["docker compose -f compose.prod.yml pull"]
        H --> I["Chạy migrations (prestart.sh)"]
        I --> J["docker compose -f compose.prod.yml up -d"]
        J --> K["docker image prune -f"]
    end

    K --> L["Hệ thống Online (https://domain.duckdns.org)"]
```

---

## 2. Chuẩn Bị Tài Khoản & Khóa Bảo Mật

### Bước 2.1: Lấy Token từ Docker Hub
1. Đăng nhập vào [hub.docker.com](https://hub.docker.com/).
2. Nhấp vào ảnh đại diện góc phải $\rightarrow$ **Account settings** $\rightarrow$ **Security**.
3. Nhấn **New Access Token** $\rightarrow$ Đặt tên `finai-cicd` $\rightarrow$ Chọn quyền **Read & Write** $\rightarrow$ Nhấn **Generate**.
4. **Sao chép mã Access Token** này (dạng `dckr_pat_...`) để dùng ở bước sau.

### Bước 2.2: Tạo Cặp Khóa SSH Key Cho VPS
1. Mở PowerShell hoặc Terminal trên máy của bạn (hoặc ngay trên VPS):
   ```bash
   ssh-keygen -t rsa -b 4096 -C "devteria-deploy@finai" -f ~/.ssh/vps_deploy_key
   ```
2. Thêm khóa công khai (`vps_deploy_key.pub`) vào danh sách ủy quyền trên VPS:
   * Trên VPS, mở file `~/.ssh/authorized_keys`:
     ```bash
     cat ~/.ssh/vps_deploy_key.pub >> ~/.ssh/authorized_keys
     chmod 600 ~/.ssh/authorized_keys
     ```
3. Lưu nội dung file khóa riêng tư `~/.ssh/vps_deploy_key` để nhập vào GitHub Secrets.

---

## 3. Cấu Hình GitHub Secrets (Repository Settings)

Truy cập vào kho lưu trữ GitHub của bạn:
👉 **Settings** $\rightarrow$ **Secrets and variables** $\rightarrow$ **Actions** $\rightarrow$ Nhấn **New repository secret** và thêm lần lượt 5 khóa sau:

| Tên Secret | Ý Nghĩa / Giá Trị Mẫu |
| :--- | :--- |
| `DOCKERHUB_USERNAME` | Tên đăng nhập tài khoản Docker Hub của bạn (ví dụ: `nguyenvana`) |
| `DOCKERHUB_TOKEN` | Token vừa tạo ở Bước 2.1 (`dckr_pat_...`) |
| `VPS_HOST` | Địa chỉ IP Public của VPS (ví dụ: `150.136.25.80`) |
| `VPS_USERNAME` | Tên người dùng máy chủ VPS (thường là `ubuntu` trên Oracle/AWS hoặc `root`) |
| `VPS_SSH_KEY` | Toàn bộ nội dung file private key `vps_deploy_key` (bắt đầu bằng `-----BEGIN OPENSSH PRIVATE KEY-----` và kết thúc bằng `-----END OPENSSH PRIVATE KEY-----`) |
| `VPS_PORT` *(tùy chọn)* | Cổng SSH (mặc định là `22`) |

---

## 4. Cấu Hình Máy Chủ VPS Ban Đầu (Chỉ Cần Làm 1 Lần Duy Nhất)

SSH vào máy chủ VPS của bạn:
```bash
ssh -i /path/to/key ubuntu@<IP_VPS>
```

### 4.1. Cài đặt Docker & Docker Compose
```bash
sudo apt update && sudo apt upgrade -y
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER
newgrp docker
sudo apt install docker-compose-plugin -y
```

### 4.2. Mở cổng Firewall trên VPS (Ubuntu)
```bash
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

### 4.3. Tạo thư mục làm việc và file cấu hình `.env`
```bash
# Tạo thư mục dự án
mkdir -p /home/ubuntu/finai
cd /home/ubuntu/finai

# Tải file compose.prod.yml mẫu về VPS
curl -fsSL https://raw.githubusercontent.com/<YOUR_GITHUB_USER>/<YOUR_REPO>/master/compose.prod.yml -o compose.prod.yml
```

Tạo file `.env` chứa thông tin cấu hình nhạy cảm:
```bash
nano .env
```
Dán nội dung cấu hình sau vào và lưu lại (`Ctrl + O`, `Enter`, `Ctrl + X`):
```env
# Tên miền (Domain DuckDNS hoặc Cloudflare)
DOMAIN=finai-demo.duckdns.org

# Docker Image từ Docker Hub của bạn
DOCKER_IMAGE=nguyenvana/finai:latest

# Khóa bí mật JWT & Quản trị
PROJECT_NAME="FinAI Enterprise"
SECRET_KEY=mot_chuoi_bao_mat_ngau_nhien_dai_32_ky_tu_123456
FIRST_SUPERUSER=admin@finai.com
FIRST_SUPERUSER_PASSWORD=AdminMatKhauManh@2026

# Cơ sở dữ liệu PostgreSQL
POSTGRES_PASSWORD=MatKhauPostgresManh@2026

# Google Gemini API Key
GEMINI_API_KEY=AIzaSyD...your_gemini_api_key...
```

---

## 5. Kích Hoạt Tự Động Hóa (Push To Deploy)

Từ máy tính cá nhân của bạn, chỉ cần commit và đẩy code lên nhánh `master` hoặc `main`:
```bash
git add .
git commit -m "feat: setup devteria ci-cd pipeline and executive report"
git push origin master
```

### Những gì sẽ tự động diễn ra:
1. **GitHub Actions** tự động nhận diện push và kích hoạt workflow `devteria-ci-cd.yml`.
2. Máy chủ ảo của GitHub sẽ tiến hành build Docker Image cho toàn bộ hệ thống (gồm cả React Vite và FastAPI).
3. Image được push lên Docker Hub dưới tên `<DOCKERHUB_USERNAME>/finai:latest`.
4. GitHub Actions SSH vào VPS, gõ lệnh `docker compose pull` và khởi động phiên bản mới nhất.
5. Toàn bộ quá trình chỉ mất khoảng **2 - 3 phút** mà không làm tốn dù chỉ 1% CPU của máy chủ VPS!
