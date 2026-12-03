# Giải quyết, đóng phiếu và đánh giá — quy trình hiện tại

Thay thế quy trình Khách hàng xác nhận đóng/đánh giá–đóng trước đây. Không thay dữ liệu cũ.

## File thay đổi trong đợt điều chỉnh

- Backend: services/staff_service.py, schemas/staff.py, services/customer_service.py.
- Frontend: frontend/src/staff/Detail.tsx, frontend/src/staff/Overview.tsx,
  frontend/src/manager/Overview.tsx (chỉ chỉnh mô tả KPI), frontend/src/customer/Completion.tsx,
  frontend/src/customer/RatingForm.tsx, frontend/src/customer/Detail.tsx.
- Kiểm tra: tests/test_review_completion.py, frontend/tests/completion.spec.ts.

## API và transaction

POST /api/v1/staff/tickets/{id}/status giữ endpoint cũ. Khi status=DA_GIAI_QUYET,
client phải gửi confirm_complete=true và expected_updated_at từ bản chi tiết đang xem.
Backend sử dụng staff_cursor(mutation=True), khóa phiếu, xác minh nhân viên phụ trách,
phân công còn hiệu lực và nhóm hoạt động; dữ liệu cũ trả 409. Trong cùng transaction,
change_status ghi mốc giải quyết (ngay_giai_quyet) và lịch sử DA_GIAI_QUYET,
sau đó ghi ngay_dong và lịch sử DA_DONG. Trạng thái cuối DA_DONG.
Nếu bước thứ hai lỗi, transaction không được commit. Không tạo đánh giá, không sửa deadline.
Trạng thái khác giữ cơ chế hiện có; Client gửi thêm version để tránh cập nhật từ dữ liệu cũ.

Phiếu DA_GIAI_QUYET cũ: backend trả can_complete_legacy nếu người phụ trách vẫn hợp lệ.
Nhân viên chọn Hoàn tất phiếu đã giải quyết và xác nhận theo cùng endpoint.
Chỉ thêm mốc đóng, không ghi lại mốc giải quyết hoặc thay thời điểm giải quyết cũ.
Nếu phân công không còn hợp lệ, Backend vẫn từ chối, không mở rộng quyền hoặc tự phân công.
Khách xem phiếu cũ chỉ nhận hướng dẫn chờ Nhân viên hoàn tất và nút làm mới.
Không tự đổi trạng thái khi GET hoặc mở trang, không có batch/migration chuyển dữ liệu.

API rating giữ trường complete để tương thích payload cũ với giá trị false.
complete=true bị từ chối 409 trước bất kỳ mutation nào. Rating chỉ INSERT đánh giá,
không UPDATE phiếu/deadline, không thêm lịch sử đóng. Owner predicate, khóa phiếu,
UniqueViolation -> 409 và validation sao 1–5 vẫn được giữ.
API close phía Khách hàng giữ route nhưng trả 409, không còn đóng phiếu.
Không cần migration hoặc sửa schema PostgreSQL.

## Điều kiện đánh giá và thống kê

REVIEW_BASE dùng chung cho danh sách và rating: trạng thái hiện tại DA_DONG,
chuyển trạng thái trước đó DA_GIAI_QUYET, không marker từ chối/hủy;
người đóng là chủ phiếu theo quy trình cũ hoặc nhân viên có phân công hiệu lực
ở thời điểm đóng. Không suy đoán hoàn tất thành công chỉ từ mã DA_DONG.
Phiếu đủ điều kiện do Nhân viên đóng được tính vào Chưa đánh giá và có thể đánh giá sau.
Giữ search theo tiêu đề, bộ lọc/sao/phân trang và sự kiện reviewsChanged.

Customer popup chỉ nhắc đánh giá phiếu DA_DONG đủ điều kiện và chưa có rating.
Để sau/X/Escape không mutation, không mở liên tục trong cùng lượt xem.
Mở lại được bằng nút trên chi tiết; gửi thành công hiển thị tick xanh, làm mới dữ liệu.
Điểm thấp không mở lại phiếu. Không có nút Khách hàng hoàn tất/đóng phiếu.
Giữ ba nhãn kết thúc: Đã hủy, Đã đóng – Nhân viên từ chối, Đã đóng.

Đã đối chiếu các bộ đếm: Staff Overview dùng trạng thái hiện tại, doneCount cộng
DA_GIAI_QUYET và DA_DONG trên từng phiếu, không cộng các dòng lịch sử.
Manager Overview cũng tổng hợp trạng thái hiện tại. Báo cáo resolutions GROUP BY
h.phieu_ma và lấy min(thoi_diem) của DA_GIAI_QUYET, nên thêm lịch sử đóng không
đếm hai lần. Chỉ sửa mô tả KPI cũ nhắc Khách xác nhận, không thiết kế lại dashboard.

## Kiểm tra và giới hạn

- 8 unit/service/API cô lập PASS: hai transition đúng thứ tự, lỗi bước đóng,
  version/xác nhận, quyền/phân công, legacy, complete bị chặn, rating độc lập/trùng và validation.
- Các phép thử transaction dùng mock kiểm tra thoát context lỗi; chưa phải thử rollback PostgreSQL thật.
- 4 ca Chrome UI fixture PASS: xác nhận/hủy phía Nhân viên, đánh giá sau đóng,
  dữ liệu Đã giải quyết cũ và ba trạng thái kết thúc. Không dùng fixture để khẳng định đã thử trên DB thật.
- TypeScript và npm run build PASS; còn cảnh báo bundle >500 KB.
- Không tự đóng hoặc đánh giá phiếu thật để thử; không sửa .env, không migration,
  không commit/push và không chạy full test suite.
