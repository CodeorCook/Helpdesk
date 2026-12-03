# Kiểm thử mật khẩu Helpdesk – 01/12/2026

## Phạm vi và môi trường

Chỉ kiểm tra xác thực, quên/đổi/reset mật khẩu, email bảo mật và hồi quy điều hướng `returnTo`. Không chạy full suite SLA, chatbot, phiếu hoặc điều phối. Không áp migration 008 lên DB_HELPDESK, không thay mật khẩu tài khoản thật, không gửi email thử ra Internet. Các thay đổi chưa commit của nhiệm vụ điều hướng và thư mục Chương 5 được bảo toàn.

| Lớp | Cách chạy thực tế | Kết quả |
|---|---|---|
| Unit/API bảo mật, auth, email cũ | `python -m unittest tests.test_password_security tests.test_auth tests.test_email_service -v` | 23 test PASS; repository/SMTP mock, không ghi DB |
| Kiểm tra URL sau bổ sung trường hợp cấu hình lỗi | Chạy riêng `PasswordSecurityTests.test_frontend_url_and_encrypted_transport` | PASS |
| PostgreSQL/API/concurrency/SMTP socket | `scripts/test_password_recovery.py --isolated-database` | Lượt cuối 11/11 PASS; database thử đã dọn |
| UI/returnTo | `npx playwright test --config playwright.navigation.config.ts --reporter=line` | 35/44 PASS ở lượt đầu; phát hiện focus popup Khách hàng và redirect sau đổi mật khẩu |
| UI sau sửa hai lỗi trên | `--grep 'shared change password'` | 12/12 PASS; bao phủ ba vai trò × Sáng/Tối × desktop/mobile |
| Hồi quy sau chặn Auth response cũ | Chạy cả hai spec, 46 ca | 45/46 PASS; một ca cố tình giữ `/auth/me` chờ bị timeout do fixture chờ sự kiện load |
| Auth response cũ sau sửa điều kiện chờ fixture | `--grep 'late auth snapshot'` với `domcontentloaded` | 2/2 PASS desktop/mobile |
| TypeScript + production build | `npm run build` | PASS; còn cảnh báo bundle >500 kB của Vite, không phải lỗi build |
| Soát diff | `git diff --check` | Không có lỗi whitespace; Git có nhắc chuyển LF/CRLF theo cấu hình máy |

Tổng cộng 46 ca UI khác nhau đã PASS qua các lượt chạy tập trung (không tuyên bố một lượt chạy 46/46 xanh khi chưa chạy lại toàn bộ). Lỗi redirect được xử lý bằng cờ phiên cần đăng nhập lại và một điểm chuyển hướng duy nhất tại ProtectedRoute, không thêm một navigate cạnh tranh. Lỗi focus được sửa bằng cách giữ nút mở popup có thể nhận lại focus; modal native vẫn chặn tương tác với nền. Auth dùng generation trong bộ nhớ để bỏ phản hồi `/auth/me` bắt đầu trước khi phiên bị xóa; đã kiểm chứng bằng phản hồi được giữ lại rồi thả sau reset. Token dùng trong URL fixture là chuỗi đánh dấu giả, không tương ứng token nào trong database.

Các unit auth cũ có kỳ vọng tài khoản khóa trả 401 trong khi code hiện hành trả 403 sau khi xác minh đúng mật khẩu. Đã chỉnh kỳ vọng theo hành vi sẵn có, đồng thời mock đọc lý do khóa để unit test không đụng CSDL. Không thay đổi nghiệp vụ khóa tài khoản để làm test xanh.

## Đối chiếu yêu cầu

| TC | Bằng chứng | Kết quả/phạm vi |
|---|---|---|
| 01 | UI link Login → Forgot | PASS fixture |
| 02–03 | API PostgreSQL: email chuẩn hóa, đủ điều kiện, không tồn tại, bị khóa; so sánh response trung lập | PASS DB thử |
| 04–07 | API reset hợp lệ/sai/hết hạn/đã dùng | PASS DB thử |
| 08 | Hai kết nối PostgreSQL đồng thời dùng một token | PASS: chỉ một request 200, request còn lại 400 |
| 09 | Login bằng mật khẩu cũ thất bại, mật khẩu mới thành công sau reset | PASS DB thử |
| 10 | Reset khi tài khoản khóa, kiểm tra trạng thái và hash không đổi | PASS DB thử |
| 11 | Popup và cùng component cho cả ba vai trò | PASS desktop/mobile, Sáng/Tối |
| 12–15 | Sai mật khẩu hiện tại, chính sách mật khẩu, khớp xác nhận, cấm dùng lại mật khẩu hiện tại, đổi thành công | PASS unit + DB thử + UI fixture |
| 16 | Dùng lại cookie cũ cho `/auth/me`, cả đổi và reset | PASS DB thử, không chỉ kiểm tra xóa cookie phía trình duyệt |
| 17 | Không đăng nhập, thiếu CSRF, Origin không hợp lệ, cố gửi account_id | PASS unit + DB thử |
| 18 | 422 không echo bí mật; repr ẩn mật khẩu/token; token không có trong request URL, history fragment được thay thế, referrer policy; envelope không plaintext | PASS các kiểm tra cụ thể; không coi đây là chứng nhận kiểm toán mọi hệ thống log/proxy bên ngoài |
| 19 | IP rate limit, email suppression trung lập, cooldown DB, concurrent issuance | PASS unit + DB thử; giới hạn đa replica cần gateway |
| 20 | SMTP sink localhost xác thực AUTH PLAIN thật, nhận hai loại MIME email, kiểm tra link fragment/30 phút, xóa envelope; mô phỏng transport fail sau commit | PASS SMTP nội bộ; chưa kiểm chứng gửi qua tài khoản SMTP nhà cung cấp hiện tại hoặc vào Inbox thật |
| 21 | CTA, refresh Login, đăng nhập sai rồi đúng, role mismatch, URL không an toàn, đăng ký, quay lại từ Forgot | PASS UI fixture |
| 22 | Ảnh và thao tác desktop/mobile, Sáng/Tối; Escape, focus, form busy và thông báo sau đổi/reset | PASS, đã xem ảnh đại diện của trang và modal |
| 23 | `tsc -b && vite build` | PASS |

## Database thử và SMTP

Script tạo database mới tên `helpdesk_password_test_<uuid>`, tạo cấu trúc tài khoản fixture tối thiểu phù hợp các cột thực tế đã đọc, áp migration 008 **chỉ tại database đó**. API thực sự ghi/đọc PostgreSQL; bài race dùng hai kết nối riêng. Không có migration hoặc thay đổi sequence/tài khoản trong DB_HELPDESK. `finally` chỉ DROP đúng tên DB thử được sinh, không dùng FORCE/không chấm dứt phiên khác. Đã kiểm tra metadata và không còn database có prefix thử sau khi dọn.

SMTP sink là server cục bộ giữ thư trong RAM, không có chuyển tiếp Internet. Nó kiểm chứng login SMTP bằng credential ngẫu nhiên chỉ dùng trong test; không log mật khẩu, token hoặc nội dung thư. Lượt đầu server fixture chưa nhận EHLO chữ thường nên một test SMTP thất bại; đã sửa fixture theo giao thức không phân biệt hoa/thường, bài SMTP chạy lại PASS. Không thay SMTP thật để chữa lỗi fixture.

## File liên quan trong nhiệm vụ này

- Backend: `api/routes/auth.py`, `schemas/auth.py`, `services/password_service.py` (mới), `services/email_service.py`.
- Migration và rollback: `docs/migrations/008_password_recovery.sql`, `008_password_recovery_rollback.sql` (mới, chưa áp trên DB thật).
- Frontend: `pages/PasswordRecovery.tsx`, `passwords.tsx`, `passwords.css` (mới); `pages/Login.tsx`, `App.tsx`, `auth.tsx`, `api.ts`, `authNavigation.ts`, `components.tsx`, `customer/Profile.tsx`, `staff/Layout.tsx`, `manager/Layout.tsx`, `index.html`; FAQ quên mật khẩu trong `pages/Home.tsx`.
- Kiểm thử: `tests/test_password_security.py`, `scripts/test_password_recovery.py`, `frontend/tests/passwords.spec.ts` (mới); `tests/test_auth.py`, `frontend/tests/navigation.spec.ts`, `frontend/playwright.navigation.config.ts`.
- Tài liệu: `README.md`, `docs/PASSWORD_RECOVERY.md`, tệp kết quả này.

## Chưa kiểm chứng hoặc cần người vận hành

1. Chưa áp 008 trên DB_HELPDESK. Hai API đổi/reset và cấp token cần các bảng mới để hoạt động bền vững.
2. `EMAIL_FRONTEND_URL` hiện tại chưa hợp lệ qua preflight; người vận hành cần đặt origin Frontend thật và restart Backend, không thay SMTP credentials.
3. Chưa gửi email đến người dùng thật hoặc xác nhận Inbox/Spam của nhà cung cấp. SMTP nội bộ không chứng minh khả năng deliverability bên ngoài.
4. Chưa có rate limit chia sẻ giữa replica; có limit từng process và cooldown theo tài khoản tại DB.
5. Refresh trang reset sau khi bỏ fragment cần mở lại link email. Email gửi bị gián đoạn có thể thành `uncertain`; không tự gửi lặp hoặc hứa SMTP exactly-once.

Không commit/push. Không sửa `.env`, SMTP/Gemini, quyền vai trò, SLA, danh mục, phiếu, lịch sử hoặc dữ liệu báo cáo để chạy test.
