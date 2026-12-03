# Báo cáo biên soạn Chương 5 Helpdesk

## Tài liệu bàn giao

- `Chuong_5_Lap_trinh_va_Kiem_thu_Helpdesk.docx`: chương độc lập, 31 hình minh họa, tổ chức theo Giao diện chung – Khách hàng – Nhân viên hỗ trợ – Quản lý.
- `screenshots/`: 37 ảnh gốc chụp trực tiếp từ ứng dụng. Giữ cả ảnh bổ sung chưa dùng trong Word.
- `DANH_SACH_HINH_ANH.md`: đối chiếu số hình, chức năng, tệp gốc, route và mục đích.
- Mục 5.2 chỉ chứa đoạn để nhóm bổ sung; không có test case, bảng PASS/FAIL hoặc kết luận kiểm thử.

Ngày biên soạn: 23/11/2026, giờ Việt Nam. Đây là tài liệu mô tả giao diện và chức năng, không phải biên bản nghiệm thu nghiệp vụ.

## Cơ sở biên soạn và định dạng

Đã tham khảo PDF `E:/OneDrive/Desktop/nhom09_baocao.pdf` về bố cục, font, chú thích và cách trình bày. Không sử dụng lại hình ảnh hoặc nội dung nghiệp vụ của đề tài mẫu.

Word sử dụng khổ A4, Times New Roman 13, lề trái 3 cm, phải 2 cm, trên 2,5 cm, dưới 2 cm; tiêu đề có Heading Styles, chú thích có trường SEQ và đánh số Hình 5.1–5.31. Ảnh được căn giữa, giữ tỷ lệ và liên kết ảnh–chú thích để tránh tách trang. Một số ảnh gốc được cắt vùng minh họa nhằm bỏ thanh trình duyệt, thông tin liên hệ không cần thiết và tăng cỡ chữ khi đưa vào báo cáo. Không sửa số liệu hoặc tạo nội dung ảnh giả.

Các trang dài được chia thành vùng chức năng: Tổng quan Quản lý, Báo cáo hiệu suất, SLA/CSAT, hiệu quả nhóm và lịch sử. Không thu toàn bộ trang dài xuống một ảnh quá nhỏ. Các ảnh thu nhỏ ở trình duyệt vẫn có giới hạn độ nét; nên ưu tiên ảnh gốc khi thay thế hoặc phóng lớn trong báo cáo chính.

## Đối chiếu chức năng

| Nhóm | Bằng chứng mã nguồn | Quan sát thực tế và phạm vi mô tả |
|---|---|---|
| Chung | `frontend/src/App.tsx`, các trang đăng nhập/đăng ký, `services/auth_service.py` | Chụp trang công khai, sử dụng các phiên có sẵn đúng vai trò; không thay đổi mật khẩu hoặc tài khoản |
| Khách hàng | `customer/Overview.tsx`, `NewTicket.tsx`, `Tickets.tsx`, `Detail.tsx`, `Reviews.tsx`, `RatingForm.tsx`, các route/service Customer | Quan sát danh sách thật, form tạo/sửa, hội thoại, danh sách và popup đánh giá; không gửi form tạo/sửa/đánh giá |
| Xét duyệt | `staff/RequestReview.tsx`, `services/staff_service.py`, route Staff | Chụp hàng đợi, biểu mẫu lập phiếu, popup từ chối. Mô tả dựa cả trên kiểm tra service; không thực hiện tiếp nhận/từ chối trong đợt chụp |
| Xử lý và điều phối khẩn | `staff/Detail.tsx`, component hội thoại, API Staff/Manager, migration 007 | Chụp phiếu có sẵn và popup yêu cầu điều phối, không gửi tin nhắn hoặc yêu cầu điều phối |
| Tài khoản | `manager/Users.tsx`, `Dialog.tsx`, `services/manager_service.py`, `auth_service.py` | Quan sát bảng và popup tạo; ảnh danh sách có email không được chèn nguyên vào Word. Không khóa/mở khóa hoặc tạo nhân viên |
| Nhóm và loại | `Groups.tsx`, `GroupDialog.tsx`, `GroupTypesDialog.tsx`, `SupportTypes.tsx`, API/service Manager | Quan sát nhóm, thành viên, danh mục, phân biệt chuyên môn N–N và nhóm mặc định; không thay đổi ánh xạ hoặc thành viên |
| SLA | `manager/SLA.tsx`, API/service SLA | Quan sát danh sách phiên bản và form tạo. Kiểm tra code về bất biến chính sách đã dùng, kích hoạt thay thế; không tạo hoặc kích hoạt chính sách |
| Báo cáo | `Reports.tsx`, `ReportTrend.tsx`, `reportCsv.ts`, `services/report_service.py` | Quan sát KPI, xu hướng, SLA, đánh giá, nhóm và lịch sử từ dữ liệu hiện có. Không gọi xuất CSV hoặc in báo cáo ứng dụng trong đợt chụp |

Nguồn chính để xác định route là `frontend/src/App.tsx`; nguồn nghiệp vụ là router/service đang có, không suy luận chỉ từ nhãn menu.

## Các điểm nghiệp vụ đã phân biệt trong nội dung

- Phiếu yêu cầu Mới chưa đồng nghĩa Phiếu hỗ trợ đã được nhân viên tiếp nhận; đề xuất không phải tự phân công.
- Xét duyệt cập nhật phiếu hiện có, giữ nội dung gốc và ghi lịch sử, không tạo bản ghi phiếu trùng.
- Không tiếp nhận là kết thúc theo diện từ chối, không phải hoàn tất hỗ trợ và không đủ điều kiện đánh giá.
- Nhân viên đánh dấu Đã giải quyết; Khách hàng xác nhận đóng theo workflow. Đánh giá một lần được kiểm tra tại Backend.
- Một nhân viên thuộc một nhóm. Một nhóm có tối đa hai loại; một loại có thể có nhiều nhóm chuyên môn nhưng tối đa một nhóm mặc định định tuyến.
- SLA theo mức ưu tiên, thời gian liên tục 24/7. Thay chính sách không tự sửa deadline phiếu cũ.
- Thống kê giải quyết dựa trên sự kiện hợp lệ; phản hồi công khai không bao gồm ghi chú nội bộ hoặc tin Khách hàng. Đánh giá lọc theo ngày gửi đánh giá.
- Báo cáo dùng khoảng thời gian nửa mở theo `Asia/Ho_Chi_Minh`; tổng hợp toàn bộ tập phù hợp trước khi phân trang lịch sử.
- In/lưu PDF của trang Báo cáo là cơ chế trình duyệt, không mô tả là API Backend tạo PDF.

## Ảnh cần người dùng bổ sung hoặc chụp lại

Không cần tạo dữ liệu chỉ để đủ số ảnh. Chỉ chụp khi có trạng thái nghiệp vụ phù hợp trong quá trình sử dụng bình thường.

| Ưu tiên | Ảnh cần bổ sung | Route/vị trí | Lưu ý chụp |
|---|---|---|---|
| Cao | Phần dưới Tổng quan Nhân viên | `/staff` | Ảnh `12_...` minh họa vùng chỉ số phía trên; chụp thêm chú giải và danh sách dưới, ảnh `13_...` hiện chưa lấy trọn hàng cuối |
| Cao | Danh sách Phiếu của tôi đầy đủ | `/staff/mine` | Chụp đủ header, tối đa 5 dòng và pagination. Ảnh `17_...` hiện chưa lấy trọn bảng, không chèn vào Word |
| Cao | Toàn bộ chi tiết Phiếu hỗ trợ phía Khách hàng | `/customer/tickets/:id` | Ảnh `38_...` mới dùng vùng hội thoại/SLA; phần lịch sử phía dưới còn thiếu. Có thể chia hai ảnh thay vì zoom quá nhỏ |
| Cao | Xác nhận đóng sau khi Đã giải quyết | `/customer/tickets/:id` | Chỉ mở popup khi có phiếu đúng trạng thái; không nhầm với hủy/từ chối |
| Trung bình | Chi tiết Phiếu yêu cầu Mới đầy đủ và popup hủy | `/customer/tickets` | Ảnh `10_...` là vùng cuối popup đang cuộn, chưa đủ toàn bộ nội dung nên không chèn |
| Trung bình | Thông báo gửi yêu cầu thành công | `/customer/tickets/new` | Chụp sau lần gửi thực tế hợp lệ, không tạo phiếu giả để minh họa |
| Trung bình | Lập phiếu thay Khách hàng | `/staff/new` | Dùng biểu mẫu chưa gửi, tránh lộ email/số điện thoại của khách |
| Trung bình | Tiếp nhận/xử lý yêu cầu điều phối khẩn | Chi tiết Manager có yêu cầu đang chờ | Hiện chưa có tình huống phù hợp để minh họa quyết định và lịch sử hoàn chỉnh |
| Trung bình | Khóa/mở khóa tài khoản và thêm thành viên | `/manager/users`, `/manager/groups` | Chỉ mở popup, không xác nhận thao tác trên tài khoản vận hành để lấy hình |
| Thấp | Hồ sơ cá nhân | Bấm thẻ identity Khách hàng | Che/cắt thông tin liên hệ không cần thiết trước khi đưa vào báo cáo |
| Có điều kiện | Chatbot AI/FAQ | Widget Trợ lý AI | Cần cấu hình Gemini hợp lệ và câu hỏi thực tế; đợt này không gửi nội dung, chưa kiểm chứng phản hồi AI |
| Có điều kiện | Thông báo email | Hộp thư nhận thực tế | Đợt này không gửi SMTP; ảnh email nên bỏ địa chỉ và thông tin không cần thiết |
| Có điều kiện | Bản in báo cáo ứng dụng | `/manager/reports` → In | Chưa thao tác nút in/CSV của ứng dụng; kiểm tra phạm vi và trang in trước khi dùng làm minh họa |

Các ảnh mới có thể chèn sau hình tương ứng rồi cập nhật trường SEQ trong Word để đánh số lại. Không có ô ảnh giả hoặc chú thích chờ ảnh trong DOCX hiện tại.

## Ranh giới xác minh và bảo toàn dữ liệu

Các giao diện đã được mở bằng phiên người dùng có sẵn và dữ liệu thật. Các thao tác ghi được đọc trong source nhưng không gửi trong quá trình biên soạn, do yêu cầu không thay đổi CSDL. Vì vậy việc có ảnh biểu mẫu không được hiểu là đã chạy kiểm thử tạo/sửa/xóa hay kiểm thử quyền đầy đủ.

Không sửa Frontend/Backend, `.env`, tài khoản hoặc dữ liệu nghiệp vụ; không chạy migration, reset DB, commit hoặc push. Kiểm tra health và metadata trước đó ghi nhận schema hiện tại đã mở rộng so với giai đoạn đầu (25 bảng, 46 khóa ngoại). Không khẳng định mô hình hiện tại còn 20 bảng, 33 khóa ngoại và không chạy lại SQL khởi tạo.

Không đưa riêng mục tích hợp AI/email vào DOCX như chức năng đã vận hành thành công vì chưa xác minh việc gọi Gemini hoặc nhận email trong đợt biên soạn này. Chưa minh họa mọi trạng thái giao diện, đặc biệt kết quả của các thao tác ghi. Các giới hạn này là phạm vi tài liệu, không phải kết luận tính năng bị lỗi.

## Kiểm tra tài liệu

Đã tạo DOCX với ảnh nhúng, Heading Styles và Caption/SEQ. Công cụ render chuẩn không tìm thấy `soffice.exe`; sử dụng Microsoft Word mở bản mới ở chế độ chỉ đọc để xuất PDF nội bộ, sau đó kết xuất các trang PNG để kiểm tra bố cục. PDF/PNG kiểm tra đặt trong `_work`, không đưa vào gói bàn giao chính. Không mở ghi hoặc thay thế báo cáo gốc của nhóm.

Kết quả rà soát cuối cùng được bổ sung bên dưới sau khi xem các trang đã kết xuất.

### Kết quả rà soát bản bàn giao

- Bản Word cuối được kết xuất bằng Microsoft Word: 31 trang A4.
- Đã xem toàn bộ 31 trang PNG của bản cuối; không có trang trắng, ảnh vượt lề, chữ chồng lấn hoặc chú thích bị tách khỏi ảnh.
- 31 hình nhúng, chú thích liên tục từ 5.1 đến 5.31, mỗi số xuất hiện một lần trong danh sách chú thích. Các ảnh giữ tỷ lệ gốc.
- Đã kiểm tra cấu trúc ZIP/OOXML của DOCX, ảnh nguồn tồn tại, ảnh có thể giải mã; định dạng có thể chỉnh sửa trong Word.
- Đã kiểm tra văn bản trích xuất không chứa thuật ngữ đề tài cũ; mục 5.2 giữ nguyên đoạn hẹn nhóm bổ sung.
- Các ảnh chụp ở mức zoom thấp có độ nét giới hạn khi phóng lớn. Ảnh của biểu mẫu và các bảng báo cáo dài được ưu tiên kích thước lớn; các ảnh cần chụp lại được ghi ở bảng trên. Một số trang để khoảng trắng nhằm giữ mỗi hình với mô tả, tránh thu nhỏ chữ thêm.
- Không chạy kiểm thử nghiệp vụ tạo/sửa/xóa trong CSDL để biên soạn tài liệu. Việc rà soát nêu trên chỉ dành cho tài liệu, không thay thế phần kiểm thử hệ thống.
- Khi ghép vào báo cáo chính: cập nhật số trang, mục lục và trường SEQ (Ctrl+A rồi F9 trong Word). Kiểm tra lại thứ tự hình nếu thêm ảnh mới.
