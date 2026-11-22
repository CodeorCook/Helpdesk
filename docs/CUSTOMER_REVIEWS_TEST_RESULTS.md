# Đánh giá hỗ trợ Khách hàng — 22/11/2026

## Chức năng và API

- Route UI: `/customer/reviews`, menu Star dưới Lịch sử yêu cầu, badge số phiếu chưa đánh giá.
- API mới: `GET /api/v1/customer/reviews?search=&review_status=pending|reviewed&stars=1..5&page=1&page_size=5`.
- API tái sử dụng: `POST /api/v1/customer/tickets/{id}/rating`, `/close` và GET chi tiết phiếu. Không thêm API sửa/xóa đánh giá.
- Response danh sách gồm `items`, `total`, `page`, `page_size` và `completed/pending/reviewed`. Ba tổng tính trên toàn bộ phiếu đủ điều kiện của chủ tài khoản, không phụ thuộc bộ lọc. Các hàng và các tổng được đọc trong cùng một SQL snapshot.
- Tìm mã/tiêu đề, lọc, sắp xếp và LIMIT/OFFSET chạy tại PostgreSQL. Phiếu chưa đánh giá trước; tiếp đến thời điểm đóng/đánh giá giảm dần, ID giảm dần.
- Popup đánh giá dùng `RatingForm` chung với `Completion`. Cùng API, giới hạn 1–5 sao và 2.000 ký tự. Không cho gửi lại trong lúc xử lý hoặc sau khi API đã xác nhận lưu.
- Sau đánh giá/đóng: sự kiện nội bộ không chứa dữ liệu cá nhân làm mới badge và danh sách đang mở. Khi đổi route cũng đọc lại badge. Không có push hoặc đồng bộ tức thời giữa các tab trình duyệt.

## Điều kiện và an toàn

Đối chiếu metadata thực tế `helpdesk.danh_gia`, `phieu_ho_tro`, `lich_su_trang_thai`, `lich_su_phan_cong` trước khi viết SQL.

Phiếu phải thuộc khách đang đăng nhập, hiện `DA_DONG`; sự kiện chuyển tới trạng thái đóng mới nhất do chính khách sở hữu thực hiện, từ `DA_GIAI_QUYET`; không thuộc loại kết thúc từ chối/hủy. Danh sách và API gửi đánh giá dùng cùng biểu thức SQL. GET chi tiết bổ sung `can_rate` để form cũ tuân thủ điều kiện này. Đánh giá cũ vẫn được hiển thị chỉ đọc tại chi tiết.

Tên nhân viên ưu tiên phân công còn hiệu lực ở sự kiện giải quyết gần nhất trước khi đóng. Khi thiếu lịch sử phù hợp, chỉ hiển thị tên người phụ trách hiện có kèm nhãn giải thích; không suy đoán người đã xử lý. Thời gian hoàn tất lấy từ sự kiện khách đóng, ngày đánh giá lấy từ `danh_gia.ngay_tao`.

Mutation giữ role guard, CSRF/Origin, khóa phiếu `FOR UPDATE` theo chủ sở hữu và transaction hiện tại; ràng buộc `UNIQUE(phieu_ma)` hiện hữu bảo vệ đánh giá trùng, trả 409. SQL tham số hóa; API không trả hội thoại, ghi chú nội bộ hoặc thông tin khách khác. Không migration, không thay đổi báo cáo/CSAT hoặc deadline SLA.

## File triển khai

- Backend: `api/routes/customer.py`, `schemas/customer.py`, `services/customer_service.py`.
- Frontend sửa: `frontend/src/App.tsx`, `frontend/src/customer/Layout.tsx`, `Detail.tsx`, `Completion.tsx`, `styles.css`.
- Frontend mới: `frontend/src/customer/Reviews.tsx`, `RatingForm.tsx`, `reviewEvents.ts`.
- Kiểm thử: `scripts/test_customer_reviews.py`, `frontend/staff-ui-tests/customer-reviews.spec.ts`, `frontend/playwright.reviews.config.ts`.

Các thay đổi README và `scripts/start_backend.ps1` đã có từ tác vụ sửa khởi động Backend trước đó, được giữ nguyên.

## Kiểm thử thực tế

```powershell
# Thư mục gốc — opt-in, không nằm trong unit suite mặc định
.\.venv\Scripts\python.exe -X utf8 scripts/test_customer_reviews.py
cd frontend
npm run build
npx playwright test --config playwright.reviews.config.ts
```

| Kiểm tra | Kết quả |
|---|---|
| API/PostgreSQL fixture rollback: 28 kiểm tra | PASS |
| Đúng chủ sở hữu; chưa đăng nhập; sai role; CSRF/Origin | PASS |
| Loại trừ yêu cầu bị từ chối/hủy, chưa xử lý/đang xử lý/tạm dừng, đóng sai workflow | PASS |
| Khách xác nhận đóng phiếu đã giải quyết → đủ điều kiện đánh giá | PASS |
| Lưu đánh giá thật trong transaction fixture; gửi lại 409, chỉ một bản ghi | PASS |
| Bộ lọc sao/trạng thái/mã, SQL injection, sắp xếp trước phân trang 5+1 | PASS |
| Chi tiết phiếu và aggregate CSAT Quản lý đọc cùng bản ghi đánh giá | PASS |
| Fingerprint và số dòng các bảng dữ liệu kiểm tra trước/sau rollback không đổi | PASS |
| Chrome desktop/mobile × Light/Dark, bốn kịch bản | PASS |
| Bảng 7 cột, badge, chọn 1–5 sao, đóng X/Hủy/Escape, focus bàn phím | PASS |
| API lỗi giữ nội dung, double click không gửi lặp, popup chỉ xem | PASS |
| Đồng bộ chi tiết yêu cầu, lọc, phân trang, empty state, không tràn trang | PASS |
| TypeScript và Vite build | PASS |

Browser dùng API mock hoàn toàn; kiểm tra PostgreSQL chạy riêng bằng TestClient với tất cả kết nối DB được giữ trong một transaction rollback và savepoint, chặn kết nối ngoài fixture. Không khởi chạy lifespan SMTP. Không gửi đánh giá vào phiếu thật. INSERT theo cơ chế identity thông thường có thể để lại khoảng trống ID; không reset sequence.

Ảnh chụp UI fixture: `frontend/test-results/reviews-desktop-light.png`, `reviews-desktop-dark.png`, `reviews-mobile-light.png`, `reviews-mobile-dark.png` (thư mục test-results bị Git ignore).

## Giới hạn

- Chưa chạy stress test tranh chấp trên hai kết nối PostgreSQL độc lập. Kiểm tra gửi trùng tuần tự, row lock và unique constraint đã có; không tuyên bố đã kiểm thử race thực tế.
- Phiếu lịch sử thiếu bằng chứng khách đóng sau giải quyết không được tự suy diễn đủ điều kiện; dữ liệu cũ không bị sửa.
- Browser fixture và API PostgreSQL được kiểm tra riêng, chưa chạy browser xuyên suốt với database test độc lập.
- Vite cảnh báo bundle JS lớn hơn 500 kB; build vẫn thành công. TestClient có cảnh báo deprecation httpx/Starlette của môi trường hiện tại.
- Playwright mặc định thiếu Chromium headless; cấu hình riêng dùng Chrome đã cài sẵn. Lượt smoke đầu thất bại vì thiếu browser và selector/mock test chưa đủ; đã sửa cấu hình/fixture và chạy lại.
- Không thêm thư viện, không commit/push, không để server kiểm thử chạy cố định trên cổng Backend 8000.
