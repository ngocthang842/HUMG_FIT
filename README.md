# HUMG_FIT — Hệ thống Trích xuất Thông tin Học bạ Phục vụ Tuyển sinh

**VNPT AI Hackathon 2026 — Track 1 (Chủ đề 03: Giáo dục)**  
**Bản thử nghiệm trực tuyến (Live Demo):** https://humg-xet-tuyen-hocba.vercel.app/

## Thành viên nhóm
- **Đặng Ngọc Thắng**
- **Nguyễn Thành Công**
- **Trịnh Hoài Đức**
- **Nguyễn An Bình**
- **Cố vấn chuyên môn:** PGS.TS Lê Hồng Anh

---

## 1. Tổng quan hệ thống

Giải pháp số hóa khép kín quy trình xét tuyển học bạ THPT cho **Trường Đại học Mỏ - Địa chất (HUMG, mã trường: MDA)** và hướng tới mở rộng cho hơn 200 trường đại học/cao đẳng trên cả nước:

1. **Lõi OCR học bạ V2 cục bộ (đã hoàn thành & kiểm chứng):**
   - Kiến trúc 3 giai đoạn siêu nhẹ (**~37,7 MB**, **0 token** API bên ngoài, giữ 100% ảnh học bạ nội bộ):
     - **Giai đoạn 1:** `PP-PicoDet-L` (`640×640`) phát hiện 6 lớp vùng (`bang_diem`, `tieu_de_cot`, `ten_mon`, `o_diem`, `ho_ten`, `lop`), loại bỏ chữ ký, lời phê và con dấu ngay từ đầu.
     - **Giai đoạn 2:** `PaddleOCR v4` tinh chỉnh với từ điển 15 ký tự (`0–9`, dấu chấm, dấu phẩy, `Đ`, `Đạt`) đọc ô điểm viết tay và in.
     - **Giai đoạn 3:** `PaddleOCR v4` đọc chữ tiếng Việt có dấu cho tên môn, họ tên, lớp kèm hậu xử lý chuẩn hóa môn hai dòng và gom đúng khối 10, 11, 12.
   - Kết quả trên **49 ảnh kiểm thử độc lập** (25 cũ + 24 mới, 1.317 ô điểm xét tuyển):
     - Phát hiện vùng bảng & ô (`mAP@0.50`): **99,4%**
     - Đọc điểm từng ô (bộ OCR riêng): **99,73%** (`100,00%` trên 25 ảnh cũ)
     - Điểm xét tuyển cả bảng (tự động từ ảnh gốc): **98,41%**
     - Nhận đúng môn xét tuyển: **99,5%**
     - Đọc đủ tên lớp (bộ OCR riêng): **91,8%**
     - Xác định đúng khối 10/11/12: **95,9%**

2. **Phần mềm xét tuyển hai cổng (`FastAPI` + `Next.js 14` + `PostgreSQL`):**
   - **Cổng công khai & Công cụ tính điểm thử:** 45 ngành đào tạo, 34 tổ hợp môn, quy tắc cộng điểm ưu tiên giảm dần từ mốc 22,5.
   - **Cổng thí sinh:** Khai báo hồ sơ, tải 3 ảnh/PDF học bạ (lớp 10, 11, 12), tự động điền bảng điểm kèm **ảnh cắt mini** ngay cạnh từng ô điểm để đối chiếu trực quan, ẩn thông tin nhạy cảm (`CCCD`, số điện thoại) ở chế độ hiển thị, tự sinh mã hồ sơ `MDA26-xxxxxx`.
   - **Cổng cán bộ duyệt (RBAC):** Hàng đợi duyệt song song, bố cục 2 cột cân đối đặt ảnh học bạ gốc cạnh bảng đối chiếu (máy đọc vs. thí sinh sửa), tự động bật cờ cảnh báo đỏ/vàng (ô mờ, sửa điểm, sai lệch công thức điểm cả năm, trùng ảnh) và ưu tiên hiển thị hồ sơ mới cập nhật.

3. **Kiến trúc tích hợp hệ sinh thái VNPT AI (Lộ trình Vòng 2):**
   - **VNPT SmartReader:** Đối chiếu chéo tên chủ hồ sơ trên học bạ bản in (ngăn tải nhầm ảnh người khác) và số hóa các file PDF/scan đề án tuyển sinh, quy chế, bảng điểm chuẩn thành kho tri thức sạch.
   - **VNPT SmartBot (RAG & LLM):** Nâng cấp trợ lý hỏi đáp từ truy xuất từ khóa (`BM25 + TF-IDF` hiện tại) lên **Semantic RAG tiếng Việt** ngay trên hạ tầng Việt Nam. Backend chỉ gọi `POST /v1/conversation` với `sender_id` ẩn danh kèm điểm tổ hợp đã xác nhận; khóa chặt Prompt chống ảo giác, không để LLM tự tính điểm.

---

## 2. Cấu trúc thư mục

```text
HUMG_FIT/
├── backend/       # FastAPI + SQLAlchemy 2 + PostgreSQL + OCR V2 (PP-PicoDet-L & PaddleOCR v4)
├── frontend/      # Next.js 14 (App Router, TypeScript) + Tailwind CSS (Cổng thí sinh & Cổng cán bộ)
├── seed/          # Dữ liệu ngành đào tạo, tổ hợp môn, câu hỏi FAQ mẫu
├── assets/        # Tài nguyên giao diện (logo, banner)
├── infra/         # Docker Compose, Nginx, script backup/restore
├── loadtest/      # Kịch bản kiểm thử tải k6
├── docs/          # Tài liệu kỹ thuật nội bộ
├── app.py         # Entrypoint triển khai backend
├── .env.example   # Mẫu biến môi trường (không commit file .env thật)
└── deploy_vps_ubuntu.sh
```

---

## 3. Phân nhánh làm việc của nhóm

| Nhánh | Thành viên phụ trách | Phạm vi dự kiến |
|---|---|---|
| `main` | Đặng Ngọc Thắng | Bản ổn định tích hợp chung, lõi OCR V2 & triển khai |
| `cong` | Nguyễn Thành Công | Luồng tích hợp API VNPT SmartBot (RAG & LLM), Prompt & backend |
| `duc` | Trịnh Hoài Đức | Chuẩn bị Kho tri thức RAG, tài liệu tuyển sinh & bộ câu hỏi kiểm thử |
| `binh` | Nguyễn An Bình | Hoàn thiện giao diện, slide/tài liệu & kiểm thử luồng người dùng |

---

## 4. Hướng dẫn cài đặt và chạy cục bộ

### Bước 1: Clone repository & tạo file môi trường
```bash
git clone https://github.com/ngocthang842/HUMG_FIT.git
cd HUMG_FIT
cp .env.example .env
```
*(Trên Windows PowerShell: `Copy-Item .env.example .env`)*

### Bước 2: Chạy Backend (`FastAPI` + OCR V2)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r ../requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Bước 3: Chạy Frontend (`Next.js 14`)
```bash
cd frontend
npm install
npm run dev
```
Truy cập giao diện tại `http://localhost:3000` (API Docs tại `http://localhost:8000/docs`).

> **Lưu ý bảo mật:** Không commit file `.env`, cơ sở dữ liệu thật (`.db`), ảnh học bạ cá nhân thật (`storage_data/`), hoặc khóa API/token lên GitHub. Toàn bộ dữ liệu thử nghiệm được kiểm soát theo đúng quy tắc trong `.gitignore`.
