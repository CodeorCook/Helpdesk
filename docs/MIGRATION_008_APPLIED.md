# Ghi nhận áp dụng migration 008

Ngày: 01/12/2026. Được người dùng cho phép áp trực tiếp sau kiểm tra an toàn.

- Kết quả: PASS, transaction đã COMMIT trên `DB_HELPDESK`, schema `helpdesk`.
- File thực thi: `docs/migrations/008_password_recovery.sql`, nguyên nội dung đã rà soát.
- SHA-256 của file: `e88af0ac80be6b618f575184037bef482ebe4f3cd5d6bc0df3fe631811387130`.
- Trước khi chạy: hai bảng/index đích chưa tồn tại, schema có quyền CREATE, `nguoi_dung.nd_ma` là bigint/primary key, không có event trigger DDL đang bật. Search path mặc định là public nhưng toàn bộ DDL định danh rõ schema helpdesk.
- Chỉ tạo `helpdesk.password_reset_token`, `helpdesk.account_email_outbox`, hai index tra cứu và hai index khóa chính. Đã xác minh 2 PK, 3 FK, 5 CHECK đều validated và định nghĩa index đúng file.
- Không có đối tượng cũ bị ghi đè, nên không tạo bản sao dữ liệu chứa mật khẩu. Đối chiếu trong bộ nhớ trước/sau: 9 tài khoản, hash mật khẩu, vai trò và trạng thái giữ nguyên; không lưu các hash này vào báo cáo.
- Không chạy rollback, migration 006/007, SQL khởi tạo hoặc DML trên dữ liệu nghiệp vụ.

## Kiểm tra nhẹ Backend

- `password_service.require_schema()` PASS với PostgreSQL hiện tại.
- `EMAIL_FRONTEND_URL` hiện tại hợp lệ qua kiểm tra cấu hình; SMTP settings hiện diện. Không sửa `.env` hoặc thông tin SMTP.
- OpenAPI của Backend đang chạy ở cổng 8000 có `/api/v1/auth/forgot-password`.
- POST thật đến endpoint trên với Origin được cho phép và email ngẫu nhiên đã xác nhận không có tài khoản: HTTP 200, nội dung trung lập như thiết kế.
- Không tạo token, không đổi mật khẩu hoặc gửi email cho tài khoản thật. Không kiểm tra đăng nhập SMTP/Inbox trong nhiệm vụ này.

Chức năng sẵn sàng để người dùng kiểm thử tiếp bằng tài khoản thử được phép. Việc HTTP 200 cho email không tồn tại xác minh tiếp nhận request và cấu hình/schema, không chứng minh thư đã được nhà cung cấp giao đến Inbox.

Không chạy full test suite và không commit/push.
