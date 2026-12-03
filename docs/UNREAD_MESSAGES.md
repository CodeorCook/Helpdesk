# Tin nhắn chưa đọc và khối SLA

## File thay đổi trong nhiệm vụ này

- Backend: `services/internal_read_service.py` (mới), `schemas/conversation.py`,
  `api/routes/staff.py`, `api/routes/manager.py`.
- Trạng thái SLA Khách hàng: `services/customer_service.py`, `schemas/customer.py`,
  `frontend/src/customer/api.ts` (chỉ bổ sung trạng thái hiển thị).
- SLA UI: `frontend/src/TicketSLA.tsx`, `frontend/src/ticket-sla.css` (mới),
  `frontend/src/customer/TicketSLAInfo.tsx`, `frontend/src/staff/Detail.tsx`,
  `frontend/src/manager/TicketDetail.tsx`.
- Thông báo: `frontend/src/chat/UnreadMessages.tsx`, `frontend/src/chat/unread.css` (mới),
  `frontend/src/chat/Conversation.tsx`, `frontend/src/chat/useStaffReadReceipts.ts`,
  `frontend/src/staff/Layout.tsx`, `frontend/src/staff/Tickets.tsx`,
  `frontend/src/manager/Layout.tsx`, `frontend/src/manager/Tickets.tsx`.
- Migration/tài liệu: `docs/migrations/009_internal_message_read.sql` và tài liệu này (mới).
- Kiểm tra: `tests/test_internal_read.py`, `frontend/tests/unread.spec.ts`,
  `frontend/playwright.unread.config.ts` (mới).

## Cấu hình cần áp dụng thủ công

Migration: `migrations/009_internal_message_read.sql`. **Đã COMMIT trên DB_HELPDESK ngày 02/12/2026**;
xem [biên bản áp dụng](MIGRATION_009_APPLIED.md). Không chạy lại script trên database này.
Script chỉ thêm `helpdesk.internal_message_read` (PK user_id/message_id, hai FK và index tra cứu message_id).
Không thay đổi tin nhắn, không đánh dấu sẵn tin cũ, không sửa bảng nghiệp vụ hoặc deadline.
Người vận hành cần duyệt và đối chiếu schema trước khi chạy đúng script trong transaction.
Không chạy lại khi bảng đã tồn tại. Không chạy migration cũ hoặc SQL khởi tạo.

Nếu thiếu bảng, API summary trả `available=false,total=null` và thông báo migration 009;
giao diện hiển thị “Tin nội bộ: cần migration 009”. API xác nhận đọc trả 503.
Hội thoại công khai và nội bộ vẫn sử dụng API gửi/đọc nội dung cũ.

## Nguyên tắc

- Tin Khách hàng: tái sử dụng `staff_message_read`, API và bộ đếm hiện có (migration 003).
- Tin nội bộ: mỗi tài khoản có receipt riêng cho từng message ID. Không có cờ dùng chung cho các Quản lý.
- Nhân viên nhận thông báo từ người gửi có vai trò Quản lý, chỉ trên phiếu đang được giao cho mình.
- Mỗi Quản lý nhận thông báo từ người gửi có vai trò Nhân viên trên các phiếu mình được phép giám sát.
- Bộ đếm dùng vai trò hiện tại của người gửi trong danh mục người dùng; không có snapshot vai trò tại thời điểm gửi.
- Tin tự gửi không được tính; hai kênh không cộng lẫn nhau.
- Khi điều phối sang nhân viên khác, nhân viên cũ mất thông báo/khả năng xác nhận đọc trên phiếu đó.
  Nhân viên mới có thể có tin lịch sử chưa đọc; các Quản lý vẫn giữ receipt cá nhân.
- Sau migration, các tin nội bộ lịch sử từ bên kia chưa có receipt sẽ được tính là chưa đọc.
- Không trả nội dung, người gửi, email hoặc thông tin cá nhân trong API summary.

## API và cập nhật UI

- GET `/api/v1/staff/messages/internal-unread`
- GET `/api/v1/manager/messages/internal-unread`
- POST `/api/v1/{staff|manager}/tickets/{id}/conversation/internal-read`
  với `message_ids` (1–100 ID dương), bảo vệ quyền và CSRF như các mutation hiện tại.
- Summary tổng hợp toàn bộ phiếu phù hợp quyền, độc lập phân trang. Chỉ là số lượng/ID phiếu.
- Receipt chỉ INSERT các ID cụ thể đúng phiếu/kênh/người nhận, có lock kiểm tra quyền và transaction,
  `ON CONFLICT DO NOTHING`. Tin phát sinh sau snapshot không bị đánh dấu theo một timestamp chung.
- UI dùng IntersectionObserver có root là vùng cuộn hội thoại; chỉ xác nhận tin hiện trong vùng nhìn,
  đúng tab, tải feed thành công, tài liệu đang hiển thị. Chưa cuộn tới tin cũ thì tin đó vẫn chưa đọc.
- Sidebar, dòng phiếu và tab dùng một provider mỗi layout; poll summary 30 giây khi trang đang hiển thị,
  không gửi request trùng, cleanup khi chuyển trang. Gửi/đọc tin và đổi route kích hoạt cập nhật.
- Hội thoại giữ polling hiện có 5 giây; danh sách Phiếu của tôi giữ polling 30 giây hiện có.
- Tin Khách hàng hiển thị badge đỏ riêng trên Phiếu của tôi; nội bộ có icon khóa và nhãn riêng.
- Không thêm endpoint nội bộ cho Khách hàng; feed Khách hàng vẫn lọc nội bộ trước LIMIT.

## SLA

Component `TicketSLA` dùng chung cho ba vai trò: trạng thái, tên chính sách, hai deadline.
Tên dài có ellipsis/title, mở đầy đủ khi focus bàn phím hoặc trên mobile.
Backend Khách hàng bổ sung trạng thái hiển thị từ đúng hàm `staff_service.sla` hiện có,
dựa trên deadline và thời điểm phản hồi đã lưu; không tính lại hạn theo chính sách mới.
Không thay đổi thuật toán SLA, ưu tiên, trạng thái hoặc dữ liệu phiếu.

## Kiểm tra đã chạy

- `npm run build` (bao gồm TypeScript): PASS; còn cảnh báo chunk >500 KB.
- `python -m unittest discover -s tests -p test_internal_read.py -v`: 9 ca PASS.
  Mock truy vấn; gồm quyền, CSRF, schema thiếu, receipt theo tài khoản/ID, chuyển nhân viên và bảo vệ feed Khách hàng.
- `npx playwright test --config playwright.unread.config.ts`: 2 ca Chrome PASS với API fixture,
  gồm tách kênh, badge dòng/sidebar/tab, đọc khi mở đúng tab, không xác nhận tin tự gửi,
  reload với trạng thái fixture đã lưu và gửi qua đúng kênh. Nhân viên ở Sáng, Quản lý ở Tối.
- Chưa kiểm thử gửi/đọc tin mới end-to-end trên PostgreSQL thật; migration 009 đã áp ngày 02/12/2026,
  truy vấn summary thật đã chạy thành công. Chưa kiểm tra đầy đủ mobile.
  Các ca fixture không chứng minh migration/receipt đã hoạt động trên DB_HELPDESK hiện tại.
- Không chạy full suite, không đổi `.env`, không commit/push.

Sau khi áp migration đã được duyệt, dùng tài khoản thử đúng vai trò gửi một tin mỗi kênh,
kiểm tra badge và mở đúng tab rồi reload. Dùng hai tài khoản Quản lý để xác minh đọc độc lập.
Không cần thay trạng thái phiếu, deadline hoặc dữ liệu lịch sử để kiểm tra.
