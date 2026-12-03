# Hệ Thống Quản Trị Trường Tiểu Học (ERP + LMS) Tích Hợp AI Lai Tự Chủ

**EduPrimary AI Platform** là nền tảng chuyển đổi số toàn diện dành riêng cho bậc Tiểu học Việt Nam (Lớp 1–5, chuẩn **Chương trình GDPT 2018**, **Thông tư 27/2020/TT-BGDĐT**, **Công văn 2345**, và tuân thủ bảo vệ dữ liệu trẻ em theo **Nghị định 13/2023/NĐ-CP**).

---

## 1. Kiến trúc Tổng thể & Lõi AI Lai 2 Tầng

| Thành phần | Công nghệ chính | Ghi chú vận hành |
|---|---|---|
| **Backend API & Realtime** | FastAPI + Pydantic v2 + SQLAlchemy 2.0 Async + Alembic | WebSocket realtime `/ws/v1/realtime` + ARQ background worker |
| **Cơ sở dữ liệu & Cache** | PostgreSQL 16 (`NullPool` cho test) + Redis 7 (`allkeys-lru` 128MB) | Sổ Audit Log & Sổ Kho (`stock_movements`) bất biến (append-only) |
| **Frontend & PWA** | Next.js 16.5 (Standalone) + React 19 + TypeScript + Tailwind CSS v4 | Mobile-first PWA, self-host 11 tệp `@mediapipe/hands` tại `/public/mediapipe/hands/` |
| **AI Tầng 1 (0đ Vĩnh viễn)** | ONNX Runtime CPU (`best.onnx`, `quickdraw.onnx`), MediaPipe Hands WASM/WebGL, Web Speech API + Vietnamese Reading Evaluator, BKT (`Bayesian Knowledge Tracing`) | Chạy nội bộ không phụ thuộc Internet/API trả phí; giới hạn 2 luồng CPU (`ORT_INTRA_OP_NUM_THREADS=2`) |
| **AI Tầng 2 (`AIProvider` Hoán đổi nóng)** | Adapter `gemini` / `openai_compatible` (Ollama, vLLM, LM Studio) / `fallback` | Bảo vệ bởi **Quota Guard**, **Content-Hash Cache** trên Postgres/Redis và **Deterministic Math Verifier** (tự kiểm chứng phép tính bằng Python AST thay vì tin kết quả LLM) |

### Lịch sử Tái sử dụng & Nâng cấp Lõi AI từ `NVTthai2802/Do-an-co-so`
- Trích xuất các mô hình ONNX & danh mục nhãn tiếng Việt tại `backend/models_store/` (`best.onnx`, `quickdraw.onnx`, `quickdraw.onnx.data`, `quickdraw_classes.txt`, `coco_classes_vi.txt`).
- Nâng cấp nhận diện Camera/AirDraw (bổ sung guard WebView Zalo/Facebook `InAppBrowserGuard`, chặn chụp liên tục mặc định bằng `SnapshotCameraGuard` tuân thủ NĐ 13/2023), chấm đọc tiếng Việt `reading_evaluator.py`, và trích xuất/tóm tắt tài liệu giáo án.

---

## 2. Danh mục 24 Phân hệ Chính thức (Đợt 0–3) & Backlog Đợt 4

### Đợt 0–3: 24 Phân hệ Vận hành Chính thức
| Nhóm | Phân hệ | Nghiệp vụ nổi bật |
|---|---|---|
| **Hồ sơ & Tổ chức (Mod 1–5)** | Học sinh, Giáo viên, Nhân viên, Phụ huynh, Năm học & Lớp học | Import/Export Excel hàng loạt, thẻ QR đăng nhập cho bé, xoay/thu hồi mã QR, mã mời phụ huynh, Kid Mode PIN 4 số |
| **Học liệu & Giáo án (Mod 6, 26)** | Khung SGK GDPT 2018 & Soạn Giáo án CV 2345 | Cây chương trình 3 bộ sách (KNTT, Cánh Diều, Chân Trời), 8 template bài tập tương tác, AI Copilot soạn giáo án, quy trình Tổ trưởng duyệt |
| **Điểm danh & Hạnh kiểm (Mod 13, 14)** | Điểm danh 1 chạm/QR & Khen thưởng Sao | Tự động chốt số suất ăn trưa sang Bếp ăn; tích hợp quy tắc cộng/trừ Sao & đổi Huy hiệu |
| **Thông tư 27 & BKT (Mod 23, 24)** | Sổ điểm TT27, Học bạ & Lộ trình BKT Cá nhân hóa | Ma trận đánh giá **T / H / C** & điểm định kỳ, khóa sổ bất biến, Bản tin 30s cho Phụ huynh, Cảnh báo sớm, xuất PDF (`DejaVuSans` Unicode) & Excel |
| **Đời sống Trường học (Mod 9, 11, 16)** | Thực đơn Bán trú, Thời khóa biểu & Lịch trường, Y tế Học đường | Tự động đối chiếu dị ứng món ăn vs hồ sơ dị ứng học sinh; nhật ký phòng y tế gửi thông báo tức thời tới Phụ huynh |
| **Tương tác & Ngoại khóa (Mod 10, 12, 15, 18, 21, 22)** | Giao việc, Sự kiện/Dã ngoại, Thông báo, Khảo sát, CLB, Chat Realtime & Ticket/Tin tức | Chat WebSocket 1-1 GVCN–PH, kiểm duyệt bình luận tin tức, phiếu đồng thuận dã ngoại, thống kê khảo sát trực quan |
| **Vận hành Mở rộng (Mod 7, 19, 20, 25)** | Tuyển sinh, Đặt Đồng phục/SGK, Đa kho Bất biến, Chấm công & Tiết dạy | Cổng tuyển sinh công khai `/admissions/apply`, xếp phòng tự động & 1-click nhập học cấp QR; Sổ kho `stock_movements` append-only (hủy đơn tạo bút toán hoàn kho); Đồng bộ tiết dạy từ TKB & xuất bảng công Excel |

### Đợt 4 (Backlog — Đã chuẩn hóa Schema & Feature Flags)
Các bảng chờ đã được migrate tại `0004_phase3_ops_inventory_future` và cô lập qua `GET /api/v1/future/status` + trang `/admin/roadmap`:
- **Module 8 (Xe bus đưa đón)**: `bus_routes`, `bus_assignments`, `bus_boarding_logs` (`ENABLE_BUS_MODULE=false`).
- **Module 17 (Thu học phí & VietQR/PayOS)**: `fee_schedules_future`, `student_invoices_future`, `payment_transactions_future` (`ENABLE_FINANCE_MODULE=false`). Lưu ý: Đơn đặt hàng Mod 19 trong Đợt 3 không tự sinh công nợ Mod 17.
- **Zalo OA ZNS Adapter**: Giao diện `ZaloOAAdapter` sẵn sàng kích hoạt (`ENABLE_ZALO_OA=false`).

---

## 3. Phân quyền 10 Vai trò (RBAC) & Tài khoản Demo

Mật khẩu chung tài khoản nhà trường: `School@2026` • Mật khẩu Phụ huynh: `Phuhuynh@2026` • PIN Kid Mode: `1234`.

| Vai trò (`role_code`) | Tên đăng nhập / Email | Ghi chú sử dụng |
|---|---|---|
| `admin_bgh` | `admin@truongtieuhoc.edu.vn` | Toàn quyền quản trị, RBAC, Audit Log & Quota AI |
| `head_of_dept` | `totruong@truongtieuhoc.edu.vn` | Duyệt giáo án tổ chuyên môn & xem báo cáo |
| `homeroom_teacher` | `gvcn3a1@truongtieuhoc.edu.vn` | GVCN Lớp 3A1: Điểm danh, Sao, Sổ điểm TT27, BKT, Chat PH |
| `subject_teacher` | `gvbm@truongtieuhoc.edu.vn` | GV Bộ môn Tiếng Anh: Giảng dạy, TKB, Chấm công |
| `academic_affairs` | `giaovu@truongtieuhoc.edu.vn` | Tuyển sinh, TKB, Hồ sơ HS/Lớp, Khóa sổ điểm |
| `administration` | `hanhchinh@truongtieuhoc.edu.vn` | Tổng hợp chấm công, xuất Excel bảng công, Ticket |
| `medical_staff` | `yte@truongtieuhoc.edu.vn` | Sổ Y tế học đường, Theo dõi dị ứng, Khám bệnh |
| `kitchen_warehouse` | `bepkho@truongtieuhoc.edu.vn` | Thực đơn bán trú, Cảnh báo dị ứng, Duyệt đơn & Xuất/Nhập kho |
| `parent` | `phuhuynh1@truongtieuhoc.edu.vn` | Theo dõi bé Minh An (`3A1`) & Bảo Châu (`1A1`), Kid Mode PIN `1234` |
| `student` | Quét thẻ QR hoặc nhập mã | Demo QR Token: `DEMO_QR_MINHAN_3A1` (hoặc `/qr-login`) |

---

## 4. Cài đặt Phát triển Cục bộ (Local Dev)

### Yêu cầu
- Docker & Docker Compose v2 (cho PostgreSQL 16 & Redis 7)
- Python 3.12+
- Node.js 22+ & npm

### Các bước chạy Dev
```bash
# 1. Sao chép file cấu hình môi trường
cp .env.example .env

# 2. Khởi chạy PostgreSQL 16 & Redis 7
docker compose up -d postgres redis

# 3. Cài đặt Backend, migrate DB và nạp dữ liệu mẫu (Waves 0-3)
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/python -m app.db.seed

# 4. Chạy Backend API (port 8000)
.venv/bin/uvicorn app.main:app --reload --port 8000

# 5. Terminal mới: Cài đặt & chạy Frontend (port 3000)
cd ../frontend
npm ci   # tự động chạy sync-mediapipe.mjs để copy WASM vào public/mediapipe/hands/
npm run dev
```
Truy cập ứng dụng tại `http://localhost:3000`, Swagger API docs tại `http://localhost:8000/docs`.

---

## 5. Hướng dẫn Triển khai Thực tế (Laptop cũ 0đ → VPS Production)

### Kịch bản A: Pilot 0đ trên Laptop cũ (Core i3 / 8GB RAM / Ubuntu Server 24.04)
1. **Chống máy tự ngủ khi gập nắp Laptop**:
   ```bash
   sudo sed -i 's/^#*HandleLidSwitch=.*/HandleLidSwitch=ignore/' /etc/systemd/logind.conf
   sudo systemctl restart systemd-logind
   ```
2. **Cấu hình `.env`**: Điền `JWT_SECRET` (ngẫu nhiên >= 32 ký tự), `CLOUDFLARE_TUNNEL_TOKEN` (trỏ HTTPS vào `frontend:3000` / `backend:8000`), và thông tin `R2_*` để backup.
3. **Khởi chạy với cấu hình giới hạn RAM cho Laptop (`docker-compose.laptop.yml`)**:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.laptop.yml up -d --build
   docker compose exec backend alembic upgrade head
   docker compose exec backend python -m app.db.seed
   ```
4. **Sao lưu tự động 02:00 sáng lên Cloudflare R2 (Free 10GB)**:
   Thiết lập crontab trên máy chủ chạy `./infra/backup/pg_backup.sh` (hỗ trợ mã hóa AES-256 trước khi đẩy lên R2 qua `awscli` hoặc `rclone`).

### Kịch bản B: Nâng cấp Production trên VPS SSD (4 vCPU / 8GB RAM)
1. Đặt `DOMAIN=truongtieuhoc.edu.vn` và `CORS_ORIGINS=https://truongtieuhoc.edu.vn` trong `.env`.
2. Khởi chạy stack Production kèm **Caddy Auto-HTTPS** & container **pg-backup** định kỳ:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
   docker compose exec backend alembic upgrade head
   ```
   Caddy (`infra/caddy/Caddyfile`) tự động cấp chứng chỉ SSL Let's Encrypt, nén Zstd/Gzip, phục vụ `/mediapipe/*` với cache bất biến 1 năm và định tuyến `/api/*`, `/ws/*` về FastAPI Backend.

---

## 6. Chuyển đổi Nhà cung cấp AI Tầng 2 bằng 1 Biến Môi Trường (`AI_PROVIDER`)

Hệ thống sử dụng pattern `AIProvider` trừu tượng tại `backend/app/modules/ai/providers/`. Chỉ cần đổi biến `AI_PROVIDER` trong `.env` và khởi động lại `backend`/`worker` (không cần sửa code):

| Giá trị `AI_PROVIDER` | Mục đích & Biến cần cấu hình |
|---|---|
| `gemini` *(mặc định)* | Dùng Google Gemini Cloud (`GEMINI_API_KEY`, `GEMINI_MODEL=gemini-2.0-flash`). Tự động hạ cấp sang nội bộ nếu hết Quota ngày (`AI_QUOTA_COPILOT_DAILY`, `AI_QUOTA_VISION_DAILY`) |
| `openai_compatible` | Kết nối **Local LLM miễn phí** qua Ollama / vLLM / LM Studio chuẩn OpenAI API (`LOCAL_LLM_BASE_URL=http://localhost:11434/v1`, `LOCAL_LLM_MODEL=qwen2.5:7b-instruct`) |
| `fallback` | Chạy hoàn toàn offline 0đ (Deterministic Math Verifier + Bộ sinh giáo án/bài tập mẫu chuẩn GDPT 2018 & CV 2345) |

---

## 7. Kiểm thử Tự động (Pytest + Next.js Build)
```bash
# Backend tests (16 integration & unit tests qua 4 Wave)
cd backend && APP_ENV=test .venv/bin/pytest -v

# Frontend TypeScript & Production Build
cd ../frontend && npx tsc --noEmit && npm run build
```
