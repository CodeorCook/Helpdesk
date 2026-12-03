# Khôi phục và đổi mật khẩu Helpdesk

## Trạng thái triển khai

Migration 008 đã được người dùng duyệt và áp trên DB_HELPDESK ngày 01/12/2026; xem [biên bản áp dụng](MIGRATION_008_APPLIED.md). Không chạy lại script CREATE TABLE. JWT hiện tại là cookie HttpOnly, có CSRF và `account_version` lấy từ `nguoi_dung.ngay_cap_nhat`; không có bảng session để xóa.

Preflight sau migration nhận diện SMTP và `EMAIL_FRONTEND_URL` hợp lệ. Backend đang chạy nhận POST Quên mật khẩu và trả HTTP 200 với email không tồn tại. Không sửa `.env`, không kiểm tra đăng nhập SMTP tới nhà cung cấp và không gửi email cho người dùng thật trong đợt áp migration.

## Các bước người vận hành cần thực hiện

1. Với DB_HELPDESK hiện tại, migration 008 đã áp xong, không chạy lại. Nếu triển khai database khác, kiểm tra [migration 008](migrations/008_password_recovery.sql) và duyệt trước khi áp. Script chỉ thêm `password_reset_token`, `account_email_outbox` và các index/khóa ngoại tương ứng; không sửa tài khoản, phiếu hoặc deadline. Không chạy lại SQL khởi tạo hoặc chạy lặp trên CSDL đã có hai bảng này.
2. Cấu hình `EMAIL_FRONTEND_URL` thành origin của Frontend, không có path/query/fragment/userinfo, ví dụ `https://helpdesk.ten-mien-cong-ty.vn`. Phải khớp deployment thực tế và danh sách `FRONTEND_ORIGINS`. Chỉ dùng `http://localhost:5173` khi phát triển cục bộ với `COOKIE_SECURE=false`; môi trường có `COOKIE_SECURE=true` từ chối localhost và HTTP.
3. Giữ nguyên cấu hình SMTP/MAIL đang hoạt động. Khởi động lại Backend để nạp cấu hình môi trường và worker; chạy lại Frontend hoặc triển khai bản build mới.
4. Với một tài khoản thử được người dùng chỉ định, tự yêu cầu khôi phục rồi xem hộp thư và thư rác. Không thực hiện trên tài khoản đang vận hành chỉ để tạo số liệu kiểm thử. Các kiểm thử tự động đã dùng SMTP sink cục bộ, không chứng minh nhà cung cấp email thực tế giao vào Inbox.

Thiếu migration, URL hoặc SMTP thì API khôi phục trả lỗi cấu hình an toàn 503, không giả vờ gửi mail. Đổi mật khẩu cũng cần migration để ghi email thông báo cùng transaction. Mở popup không tạo token, không gửi email hoặc thay đổi mật khẩu.

## API và luồng

| API | Quyền và bảo vệ | Kết quả |
|---|---|---|
| `POST /api/v1/auth/forgot-password` | Công khai, Origin hợp lệ, email được chuẩn hóa/validate, giới hạn IP/email | Thông báo trung lập cho email tồn tại, không tồn tại, khóa hoặc bị giới hạn theo email; không trả token/người dùng/vai trò |
| `POST /api/v1/auth/reset-password` | Công khai, Origin hợp lệ, token 43 ký tự base64url, giới hạn IP | Kiểm tra token, thời hạn, phiên bản và trạng thái tài khoản; đổi mật khẩu và dùng hết token trong transaction, không tự đăng nhập |
| `POST /api/v1/auth/change-password` | Phiên đang hoạt động, Origin + CSRF, đúng mật khẩu hiện tại | Chỉ đổi mật khẩu của chính user trong phiên; từ chối trường account_id hoặc dữ liệu ngoài schema |

Body reset: `token`, `password`, `password_confirmation`. Body change: `current_password`, `password`, `password_confirmation`. Mật khẩu mới theo cùng chính sách đăng ký: 12–1024 ký tự, có chữ và một ký tự không phải chữ; hỗ trợ passphrase. Không lưu hoặc gửi mật khẩu qua email.

Frontend có `/forgot-password`, `/reset-password` và biểu mẫu Đổi mật khẩu dùng chung trong popup tài khoản của cả ba vai trò. Khách hàng tiếp tục dùng popup chỉnh hồ sơ sẵn có. Nhân viên/Quản lý có popup đọc thông tin tài khoản từ Auth và nút Đổi mật khẩu, không thêm API sửa hồ sơ hoặc mục sidebar mới.

`returnTo` hợp lệ được giữ khi chuyển Login → Quên mật khẩu → Login. Link email không chứa returnTo hoặc dữ liệu tài khoản. Sau reset thành công người dùng quay về Login; không tự khôi phục một đích đến không được gửi qua email. Các route reset/auth và query chứa token không được dùng làm returnTo. Sau đổi mật khẩu, ProtectedRoute là điểm duy nhất chuyển tới Login và hiển thị thông báo thành công.

## Token, phiên và xử lý đồng thời

- Token lấy từ CSPRNG 32 byte (256 bit), hạn 30 phút theo đồng hồ PostgreSQL. Bảng kiểm chứng chỉ lưu SHA-256 digest, ID tài khoản, phiên bản, hạn và thời điểm đã dùng.
- Outbox cần giữ bí mật có thể giải mã để gửi email bất đồng bộ. Vì vậy nó giữ **phong bì Fernet mã hóa**, không phải token/link plaintext. Khóa được dẫn xuất HMAC theo mục đích riêng từ JWT secret hiện hành; không thêm khóa mặc định hoặc in khóa ra log. Phong bì bị xóa sau gửi, thất bại cuối, hết hạn hoặc hủy. Phải bảo vệ cả database lẫn JWT secret; người có đồng thời hai nguồn đó có thể giải mã phong bì còn chờ.
- Khi cấp lại, token cũ bị thu hồi. Có cooldown một phút theo tài khoản ở PostgreSQL. Khóa hàng tài khoản trước rồi khóa token, cùng thứ tự cho các luồng cấp/đổi/reset. Hai request dùng cùng token chỉ một request commit.
- Thay mật khẩu cập nhật hash Argon2id và tăng `ngay_cap_nhat` đơn điệu. `current_user()` hiện có so sánh `account_version`, nên cookie cũ bị từ chối ngay ở request xác thực tiếp theo. Không cần đổi mô hình session hoặc thêm bảng session. Cookie của trình duyệt thực hiện thao tác được xóa, Auth/CSRF trong bộ nhớ Frontend được làm sạch.
- Không cập nhật vai trò, trạng thái khóa, hồ sơ hay dữ liệu phiếu. Token phát hành trước thay đổi phiên bản tài khoản không còn hợp lệ. Tài khoản bị khóa không thể dùng recovery tự mở khóa.
- Audit dùng `core.audit.record()` sau commit với action `password.reset`/`password.changed` và ID tài khoản; không ghi mật khẩu, digest, token, email hoặc nội dung thư.

## Email và khả năng vận hành

Worker được nối vào lifespan SMTP hiện có, cùng cấu hình SMTP/MAIL, STARTTLS, timeout và cách xử lý lỗi. Outbox phiếu hiện tại được giữ nguyên vì khóa `(phieu_ma,event)` không phù hợp với sự kiện tài khoản. Outbox tài khoản được ghi trong transaction thay mật khẩu; SMTP thực hiện sau commit nên lỗi kết nối không đảo ngược mật khẩu đã thay đổi.

Hai loại thư: liên kết đặt lại mật khẩu, và thông báo thời điểm thay mật khẩu theo giờ Việt Nam. Email nhận lấy từ tài khoản trong DB, không lấy từ client đổi mật khẩu. Nội dung HTML được escape. Log chỉ có loại sự kiện/trạng thái và loại exception an toàn.

Link email dùng fragment `/reset-password#token=...`, tránh gửi token trong request URL/access log. Frontend thay thế history entry để bỏ fragment khi đã đọc, chỉ giữ token trong state bộ nhớ; có `Referrer-Policy` qua meta `no-referrer`. Không có token trong localStorage/sessionStorage. Refresh trang reset sau khi fragment đã bỏ sẽ yêu cầu mở lại link email; đây là giới hạn có chủ đích để không lưu token lâu dài.

Mail pending được retry tối đa ba lần theo phân loại lỗi; sự cố sau khi bắt đầu gửi được đánh dấu `uncertain`, không tự gửi lặp vì SMTP có thể đã nhận. Claim `sending` bị gián đoạn quá hai phút cũng thành `uncertain`. Không hứa exactly-once SMTP. Sau khi đổi JWT secret, phong bì đang chờ không giải mã được; cần yêu cầu link mới, không khôi phục khóa cũ chỉ để gửi thư.

Giới hạn IP/email nằm trong từng process giống cơ chế đăng nhập hiện tại: 5 yêu cầu quên mật khẩu/phút và tối đa 20/giờ/IP, 3 lần/email/giờ (sau đó vẫn trả thông báo trung lập), reset/đổi tối đa 10/phút và 20/giờ/IP. Cooldown tài khoản ở DB áp dụng xuyên worker. Khi triển khai nhiều worker/replica cần rate limit ở gateway/shared store; không mô tả limiter bộ nhớ là giới hạn phân tán. Thời gian phản hồi có sàn 500 ms và jitter nhỏ; không cam kết loại bỏ mọi side-channel thời gian qua mạng.

## Rollback và kiểm thử

[Script rollback riêng](migrations/008_password_recovery_rollback.sql) chỉ để người vận hành cân nhắc sau khi ngừng endpoint/worker recovery. Nó xóa token và hàng đợi email bảo mật, không xóa tài khoản/phiếu, và **không khôi phục mật khẩu cũ** đã được đổi. Không chạy tự động và không dùng CASCADE.

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_password_security tests.test_auth tests.test_email_service -v
# Opt-in: tạo DB helpdesk_password_test_<uuid>, áp 008 ở DB đó, SMTP chỉ ở 127.0.0.1, cuối cùng dọn DB thử.
.\.venv\Scripts\python.exe scripts/test_password_recovery.py --isolated-database
cd frontend
npm run build
npx playwright test --config playwright.navigation.config.ts --reporter=line
```

Script DB thử cần quyền CREATE DATABASE trên cluster; nếu không có quyền thì dừng, không chuyển sang ghi DB_HELPDESK. Không khởi động lifespan worker thật trong API tests. Chi tiết kết quả nằm trong `PASSWORD_RECOVERY_TEST_RESULTS.md`.

Tham khảo bảo mật: [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).
