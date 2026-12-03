# Migration 009 — ghi nhận áp dụng

Ngày 02/12/2026. Người dùng cho phép áp trực tiếp trên DB_HELPDESK sau kiểm tra an toàn.

- PASS: đã chạy nguyên file `migrations/009_internal_message_read.sql`, transaction COMMIT thành công.
- Database `DB_HELPDESK`, schema `helpdesk`; trước khi áp, bảng và index đích chưa tồn tại.
- SHA256: `c8f976774cdd2253f9d7aa394bc49a885b24dcfdd47afd0a00018a4c8aaaf076`.
- Đúng 3 cột: user_id bigint NOT NULL, message_id bigint NOT NULL, read_at timestamptz NOT NULL DEFAULT clock_timestamp().
- PK (user_id,message_id); FK tới nguoi_dung(nd_ma) và tin_nhan(tn_ma), đều validated.
- Hai index: internal_message_read_pkey và ix_internal_read_message.
- Không có DDL event trigger đang bật. Không chạy lại migration 001–008, rollback hoặc SQL khởi tạo.
- Số tin nhắn trước/sau migration không đổi; bảng receipt mới có 0 dòng ngay sau khi áp.
- Không gửi tin nhắn hoặc xác nhận đọc trên phiếu nghiệp vụ thật, không sửa dữ liệu bảng cũ.

Kiểm tra sau áp:

- Truy vấn service summary thật cho một tài khoản Nhân viên và một Quản lý đang hoạt động: available=true, SQL chạy thành công.
  Chỉ SELECT; không ghi receipt, không in danh tính hoặc nội dung tin nhắn.
- OpenAPI Backend đang chạy cổng 8000 đã đăng ký endpoint summary cho cả hai vai trò.
- 9 ca unit/API cô lập: PASS; kiểm tra phân quyền, CSRF, per-account receipts, đúng ID/kênh,
  tự gửi, phiếu chuyển nhân viên và lọc tin nội bộ khỏi feed Khách hàng.
- Hai ca UI Chrome fixture: PASS (exit code 0); kiểm tra badge Khách hàng/nội bộ, mở đúng tab,
  cập nhật receipt, không đánh dấu tin tự gửi, reload, gửi đúng kênh và khối SLA.
  Không dùng fixture để khẳng định gửi/đọc tin mới đã thử trên PostgreSQL thật.

Sau khi áp, tin nội bộ lịch sử từ bên kia chưa có receipt cũng được tính là chưa đọc theo thiết kế.
Chưa thử gửi/đọc tin mới end-to-end trên DB thật vì không có phiếu/tài khoản được xác định rõ là dữ liệu thử.
Không sửa Frontend nên không chạy lại build. Không sửa .env, không commit/push.
