# Hệ thống quản lý hỗ trợ khách hàng

Phạm vi áp dụng: công ty giả định kinh doanh và cung cấp dịch vụ nội thất.

Backend FastAPI được giữ tại thư mục gốc; frontend React + Vite + TypeScript nằm trong `frontend/`.
Đã triển khai xác thực, đăng ký công khai chỉ cho Khách hàng và toàn bộ luồng Khách hàng: tạo/tra cứu phiếu, chi tiết/lịch sử, trao đổi công khai, tệp, hồ sơ, đóng và đánh giá. Đã bổ sung nghiệp vụ Nhân viên hỗ trợ theo Phương án: hàng đợi/đề xuất, tiếp nhận có xác nhận, lập phiếu thay khách, phân loại/ưu tiên/chuyển trong nhóm, trao đổi công khai/nội bộ, tệp và giải quyết. Đã có quản lý tài khoản/quyền, nhóm/thành viên/routing, điều phối khác nhóm, chính sách SLA và báo cáo thật. SLA tự áp cho phiếu mới khi có chính sách.

## Chạy trên Windows / VS Code

Mở thư mục dự án trong VS Code. Terminal PowerShell thứ nhất, tại thư mục gốc Backend:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Chỉ thực hiện nếu CHƯA có .env; giữ nguyên .env hiện có.
# Copy-Item .env.example .env
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_backend.ps1 -Reload
```

Không bắt buộc activate virtualenv, không cần thay ExecutionPolicy. Backend: `http://127.0.0.1:8000`, Swagger: `http://127.0.0.1:8000/docs`, health: `http://127.0.0.1:8000/health/db`.

Script khởi động cố định thư mục/module Helpdesk, kiểm tra hai route xác thực trước khi chạy và dùng cổng 8000 khớp Vite proxy. `-ExecutionPolicy Bypass` chỉ áp dụng cho process PowerShell này, không đổi thiết lập máy. Nếu chạy từ thư mục khác, truyền đường dẫn tuyệt đối tới `scripts/start_backend.ps1`. Không chạy đồng thời Backend khác trên cổng 8000. Có thể kiểm tra `/openapi.json`: phải có `/api/v1/auth/login` và `/api/v1/auth/me`; `/auth/me` trả 401 khi chưa đăng nhập là bình thường.

Terminal thứ hai:

```powershell
cd frontend
npm ci
npm run dev
```

Frontend: `http://localhost:5173`. Dùng đúng hostname localhost; nếu đổi hostname/port, sửa `FRONTEND_ORIGINS` và cấu hình Vite tương ứng. Dev server proxy `/api` tới `http://127.0.0.1:8000` để cookie cùng origin với giao diện.

```powershell
npm run build
```

## Quên và đổi mật khẩu

Đã có code cho `/forgot-password`, `/reset-password` và Đổi mật khẩu trong popup tài khoản của ba vai trò. Cần người vận hành duyệt/áp dụng migration 008 và cấu hình origin `EMAIL_FRONTEND_URL` hợp lệ trước khi dùng; ứng dụng không tự chạy migration. Không reset tài khoản hiện hữu khi triển khai.

Xem [hướng dẫn mật khẩu, migration và bảo mật](docs/PASSWORD_RECOVERY.md) và [kết quả kiểm thử tập trung](docs/PASSWORD_RECOVERY_TEST_RESULTS.md). Giữ nguyên SMTP/MAIL hiện có; email bảo mật dùng worker/outbox, không gửi mật khẩu qua email. Mọi phiên cũ bị vô hiệu hóa khi đổi/reset mật khẩu thành công.
