from pathlib import Path
from PIL import Image
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import json

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / '_work' / 'figures'
FIG.mkdir(exist_ok=True)
# Original browser captures are preserved; only the illustration viewport is cropped.
sections = [
('5.1.1. Giao diện chung', [
('01_trang_chu.png',(0,0,1440,1000),'Trang giới thiệu hệ thống','/',
'Trang giới thiệu trình bày phạm vi hỗ trợ của hệ thống Helpdesk trong bối cảnh doanh nghiệp kinh doanh nội thất. Người truy cập có thể tìm hiểu cách gửi yêu cầu và chuyển đến chức năng đăng nhập hoặc đăng ký. Khu vực này phục vụ người dùng chưa xác thực, tách biệt với không gian làm việc của từng vai trò.'),
('02_dang_nhap.png',None,'Đăng nhập hệ thống','/login',
'Người dùng đăng nhập bằng email và mật khẩu. Sau khi xác thực, hệ thống xác định vai trò để cung cấp không gian làm việc tương ứng cho Khách hàng, Nhân viên hỗ trợ hoặc Quản lý. Các API được bảo vệ tiếp tục kiểm tra phiên và trạng thái tài khoản; việc hiển thị menu ở giao diện không thay thế kiểm tra quyền tại Backend.'),
('03_dang_ky.png',None,'Đăng ký tài khoản Khách hàng','/register',
'Chức năng đăng ký công khai dành cho Khách hàng, yêu cầu thông tin họ tên, email, mật khẩu và xác nhận mật khẩu. Nhân viên hỗ trợ không được tự cấp quyền qua biểu mẫu này. Việc tạo tài khoản Nhân viên hỗ trợ được thực hiện trong phân hệ Quản lý, phù hợp với sự phân chia trách nhiệm của hệ thống.')]),
('5.1.2. Giao diện và chức năng Khách hàng',[
('04_khach_hang_tong_quan.png',(480,175,1230,740),'Tổng quan dành cho Khách hàng','/customer',
'Trang Tổng quan cung cấp các chỉ số liên quan đến yêu cầu của Khách hàng đang đăng nhập và bảng các phiếu gần đây. Bảng lấy tối đa năm bản ghi từ Backend, sắp xếp theo thời gian cập nhật. Người dùng có thể mở một phiếu hoặc chọn Xem tất cả để đến Lịch sử yêu cầu; các số liệu không được lấy từ dữ liệu của khách khác.'),
('05_khach_hang_tao_yeu_cau.png',(565,160,1150,740),'Tạo Phiếu yêu cầu','/customer/tickets/new',
'Khách hàng nhập tiêu đề, chọn loại hỗ trợ đang hoạt động, mô tả vấn đề và có thể đính kèm tệp minh chứng. Khi gửi hợp lệ, hệ thống ghi nhận Phiếu yêu cầu ở trạng thái Mới để Nhân viên hỗ trợ xem xét. Nhóm mặc định hỗ trợ việc định tuyến; hệ thống không tự phân công nhân viên ngay khi Khách hàng gửi yêu cầu.'),
('06_khach_hang_lich_su.png',(480,175,1230,760),'Lịch sử yêu cầu của Khách hàng','/customer/tickets',
'Lịch sử yêu cầu tập hợp các phiếu do Khách hàng gửi, bao gồm yêu cầu chờ xét duyệt và những phiếu đã chuyển sang quá trình hỗ trợ. Bộ lọc cho phép tra cứu theo tiêu đề, loại hỗ trợ, trạng thái và thời gian. Danh sách sử dụng phân trang Backend với tối đa năm phiếu mỗi trang; khi chuyển trang, các điều kiện lọc đang áp dụng được giữ lại.'),
('11_khach_hang_sua_yeu_cau.png',(448,147,1088,756),'Chỉnh sửa Phiếu yêu cầu chưa được tiếp nhận','/customer/tickets',
'Từ chi tiết một yêu cầu còn ở trạng thái Mới và chưa có lịch sử phân công, Khách hàng có thể mở hộp thoại chỉnh sửa tiêu đề, loại hỗ trợ và nội dung. Hệ thống kiểm tra lại điều kiện ở Backend trước khi lưu nhằm tránh sửa yêu cầu đã được nhân viên tiếp nhận trong thời gian biểu mẫu đang mở. Chức năng hủy cũng chỉ áp dụng khi yêu cầu còn thỏa điều kiện chờ tiếp nhận, không phải thao tác kết thúc một Phiếu hỗ trợ đang xử lý.'),
('38_khach_hang_chi_tiet_ho_tro.png',(480,265,1220,810),'Hội thoại và thông tin SLA của Phiếu hỗ trợ','/customer/tickets/521',
'Sau khi được tiếp nhận, trang chi tiết hiển thị Nhân viên hỗ trợ phụ trách, nội dung yêu cầu, hội thoại công khai và các hạn SLA đã lưu. Khách hàng có thể theo dõi thông điệp trao đổi, sự kiện tiếp nhận và tệp đính kèm. Ghi chú nội bộ được tách khỏi API dành cho Khách hàng. Khi nhân viên đánh dấu Đã giải quyết, bước xác nhận đóng thuộc về Khách hàng theo quy trình của hệ thống.'),
('07_khach_hang_danh_gia.png',(480,175,1230,665),'Danh sách đánh giá hỗ trợ','/customer/reviews',
'Trang Đánh giá hỗ trợ giúp Khách hàng nhận biết các phiếu đã hoàn tất đủ điều kiện đánh giá và các đánh giá đã gửi. Những dòng chưa đánh giá được nhấn nền và hiển thị lời mời Đánh giá ngay; người dùng có thể mở hộp thoại từ toàn bộ dòng. Bộ lọc, chỉ số tổng hợp và phân trang hỗ trợ theo dõi lịch sử phản hồi mà không cần mở lần lượt từng phiếu.'),
('08_khach_hang_popup_danh_gia.png',(448,115,1088,790),'Hộp thoại gửi đánh giá hỗ trợ','/customer/reviews',
'Khách hàng chọn từ một đến năm sao và có thể bổ sung nhận xét cho Phiếu hỗ trợ đã được đóng đúng quy trình. Backend kiểm tra quyền sở hữu và điều kiện hoàn tất, đồng thời ngăn gửi nhiều đánh giá cho cùng một phiếu. Yêu cầu bị từ chối hoặc bị hủy không được coi là một lần hỗ trợ hoàn tất để đánh giá.'),
('09_khach_hang_xem_danh_gia.png',(448,205,1088,699),'Xem nội dung đánh giá đã gửi','/customer/reviews',
'Đối với phiếu đã đánh giá, hộp thoại thể hiện số sao, nội dung nhận xét và thời điểm gửi. Cách trình bày chỉ đọc giúp Khách hàng tra cứu lại phản hồi đã ghi nhận và phân biệt với biểu mẫu gửi mới. Thông tin được truy xuất theo tài khoản đang đăng nhập, không mở quyền xem đánh giá riêng của khách khác.')]),
('5.1.3. Giao diện và chức năng Nhân viên hỗ trợ',[
('12_nhan_vien_tong_quan.png',(375,175,1345,680),'Tổng quan công việc Nhân viên hỗ trợ','/staff',
'Trang Tổng quan hỗ trợ nhân viên nhận biết khối lượng công việc, yêu cầu chờ tiếp nhận và các dấu hiệu cần chú ý về thời hạn. Các thẻ chỉ số và biểu đồ tóm tắt sử dụng dữ liệu trong phạm vi được phép truy cập. Nhân viên chuyển từ các khối tổng hợp đến hàng đợi hoặc danh sách phiếu được giao để thực hiện nghiệp vụ cụ thể.'),
('14_nhan_vien_hang_doi.png',(445,178,1300,625),'Hàng đợi yêu cầu chờ tiếp nhận','/staff/queue',
'Hàng đợi hiển thị các yêu cầu phù hợp với phạm vi nhóm của nhân viên, kèm thông tin thời gian chờ và nhãn Ưu tiên cho bạn khi có đề xuất. Nhãn này hỗ trợ lựa chọn công việc, không đồng nghĩa với việc nhân viên đã được phân công. Chỉ khi nhân viên kiểm tra và lập Phiếu hỗ trợ thành công, hệ thống mới ghi nhận người phụ trách và lịch sử tiếp nhận.'),
('15_nhan_vien_xet_duyet.png',(545,146,1115,810),'Xem yêu cầu và lập Phiếu hỗ trợ','/staff/requests/522',
'Màn hình đặt nội dung Khách hàng gửi bên cạnh biểu mẫu chuẩn hóa để nhân viên đối chiếu trước khi tiếp nhận. Nhân viên điều chỉnh tiêu đề, loại hỗ trợ, mô tả và chọn mức ưu tiên. Thao tác lập Phiếu hỗ trợ cập nhật bản ghi yêu cầu hiện có, bảo toàn nội dung gốc, ghi lịch sử phân công và chuyển sang Đang xử lý; không tạo thêm một phiếu trùng cho cùng yêu cầu web. Hạn SLA được xác định theo ưu tiên và mốc Khách hàng gửi yêu cầu, với xác nhận riêng khi xử lý dữ liệu cũ thiếu thông tin giai đoạn.'),
('16_nhan_vien_khong_tiep_nhan.png',(448,247,1088,657),'Xác nhận không tiếp nhận yêu cầu','/staff/requests/522',
'Nếu yêu cầu chưa đủ điều kiện hỗ trợ hoặc nằm ngoài phạm vi xử lý, nhân viên mở hộp thoại Không tiếp nhận và nhập lý do. Backend kiểm tra yêu cầu vẫn chưa được phân công trước khi ghi nhận kết thúc theo diện từ chối. Trường hợp này được phân biệt với Phiếu hỗ trợ đã giải quyết và được Khách hàng xác nhận hoàn tất.'),
('18_nhan_vien_chi_tiet.png',(550,145,1110,700),'Không gian xử lý Phiếu hỗ trợ của nhân viên','/staff/tickets/521',
'Trang chi tiết tập hợp hội thoại, thông tin phiếu, SLA và các thao tác xử lý theo quyền của nhân viên đang phụ trách. Trao đổi công khai với Khách hàng được tách khỏi trao đổi nội bộ với Quản lý. Nhân viên theo dõi hạn phản hồi, hạn giải quyết thực tế và cập nhật trạng thái phù hợp; đánh dấu Đã giải quyết không thay thế thao tác xác nhận đóng của Khách hàng. Lịch sử trò chuyện và xử lý được giữ khi có điều phối.'),
('19_nhan_vien_dieu_phoi_khan.png',(448,143,1088,762),'Gửi yêu cầu điều phối khẩn lên Quản lý','/staff/tickets/521',
'Khi cần sự can thiệp của Quản lý, nhân viên đang phụ trách có thể gửi yêu cầu điều phối khẩn kèm lý do. Việc gửi yêu cầu không tự chuyển phiếu sang Quản lý và không tự thay đổi người được giao. Quản lý xem xét rồi thực hiện quyết định điều phối theo các ràng buộc về nhóm, nhân viên, trạng thái và dữ liệu cập nhật đồng thời.')]),
('5.1.4. Giao diện và chức năng Quản lý',[
('21_quan_ly_tong_quan.png',(480,157,1220,567),'Tổng quan Helpdesk dành cho Quản lý','/manager',
'Tổng quan Helpdesk sử dụng biểu đồ vòng và các khối thông tin để phản ánh tình hình vận hành. Quản lý chọn Hôm nay, 7 ngày qua hoặc Tháng này để thay đổi phạm vi thống kê. Các phân đoạn biểu đồ liên kết đến tập phiếu phù hợp; tình trạng quá hạn SLA được tách rõ khi phân nhóm để không cộng trùng một phiếu vào tổng thể.'),
('22_quan_ly_tong_quan_tiep.png',(480,87,1220,355),'Phân bổ công việc và chỉ số chất lượng dịch vụ','/manager',
'Khu vực phân bổ thể hiện tỷ trọng công việc giữa các nhóm, kết hợp các chỉ số về SLA, thời gian phản hồi và đánh giá khách hàng. Các chỉ số không đủ mẫu được thể hiện là chưa có dữ liệu thay vì điền một tỷ lệ mặc định. Danh sách cần can thiệp ở bên dưới hỗ trợ Quản lý chuyển đến chức năng giám sát và điều phối, không thực hiện giao hoặc đóng phiếu bằng thay đổi trạng thái giao diện.'),
('24_quan_ly_tao_nhan_vien.png',(498,135,1038,769),'Tạo tài khoản Nhân viên hỗ trợ','/manager/users',
'Từ danh sách Tài khoản và phân quyền, Quản lý mở hộp thoại tạo nhân viên, nhập họ tên, email, số điện thoại nếu có và mật khẩu ban đầu được xác nhận lại. Backend tạo thông tin người dùng và nhân viên trong cùng giao dịch, gán vai trò Nhân viên hỗ trợ và lưu mật khẩu dưới dạng băm. Danh sách cũng cung cấp khóa hoặc mở khóa sau xác nhận, đồng thời bảo vệ tài khoản Quản lý đang đăng nhập, Quản lý hoạt động cuối cùng và nhân viên còn phiếu chưa kết thúc.'),
('26_quan_ly_chi_tiet_nhom.png',(421,130,1115,774),'Chi tiết nhóm hỗ trợ và thành viên','/manager/groups',
'Hộp thoại nhóm gom thông tin tên, mô tả, trạng thái, loại hỗ trợ phụ trách, thống kê phiếu và danh sách thành viên. Quản lý có thể cập nhật nhóm hoặc mở hộp thoại thêm thành viên mà không chuyển sang một trang biểu mẫu dài. Mỗi nhân viên chỉ thuộc một nhóm; thao tác bỏ thành viên phải tuân thủ các điều kiện nghiệp vụ ở Backend.'),
('27_quan_ly_anh_xa.png',(421,232,1114,671),'Cập nhật chuyên môn và nhóm mặc định của loại hỗ trợ','/manager/groups',
'Popup Cập nhật loại hỗ trợ phân biệt quan hệ chuyên môn với nhóm mặc định dùng để định tuyến. Một loại có thể do nhiều nhóm cùng phụ trách, trong khi mỗi nhóm được gắn tối đa hai loại; mỗi loại chỉ có tối đa một nhóm mặc định. Thêm chuyên môn không tự đổi nhóm mặc định và không chuyển phiếu đã tiếp nhận. Bỏ quan hệ hoặc thay đổi mặc định yêu cầu xác nhận, đồng thời được kiểm tra giới hạn và xung đột tại Backend.'),
('28_quan_ly_loai_ho_tro.png',(480,160,1220,789),'Quản lý danh mục loại hỗ trợ','/manager/groups?tab=types',
'Tab Loại hỗ trợ cho phép tra cứu, thêm và chỉnh sửa danh mục, theo dõi trạng thái hoạt động và các nhóm liên quan. Ngừng hoạt động loại hỗ trợ loại bỏ lựa chọn đó khỏi việc tạo yêu cầu mới nhưng vẫn giữ liên kết với dữ liệu lịch sử. Xóa vật lý chỉ được chấp nhận khi Backend xác nhận không có tham chiếu cần bảo toàn; không xóa dây chuyền phiếu hoặc lịch sử.'),
('29_quan_ly_giam_sat.png',(480,170,1230,771),'Giám sát và điều phối phiếu','/manager/tickets',
'Trang Giám sát phiếu cung cấp bộ lọc cơ bản theo mã hoặc tiêu đề, loại hỗ trợ, trạng thái và nhóm; các điều kiện mở rộng được đặt trong bộ lọc nâng cao. Màu trạng thái và mức ưu tiên hỗ trợ nhận biết công việc cần can thiệp. Bảng lấy tối đa năm phiếu mỗi trang từ Backend; nút làm mới sử dụng bộ lọc đã áp dụng và giữ vị trí trang khi còn hợp lệ.'),
('31_quan_ly_phan_cong.png',(498,148,1038,754),'Hộp thoại phân công lại Phiếu hỗ trợ','/manager/tickets/521',
'Quản lý chọn nhân viên đích, phương án cập nhật phù hợp và lý do điều phối trong hộp thoại phân công lại. Backend kiểm tra trạng thái phiếu, tư cách thành viên nhóm, quyền thao tác và phiên bản dữ liệu trước khi thay thế phân công có hiệu lực. Thao tác được ghi lịch sử, giữ hội thoại và không âm thầm tính lại deadline SLA của phiếu.'),
('32_quan_ly_sla.png',(488,160,1230,470),'Danh sách chính sách SLA theo mức ưu tiên','/manager/sla',
'Danh sách SLA trình bày tên, phiên bản, ưu tiên, thời hạn phản hồi, thời hạn giải quyết, hiệu lực và số phiếu tham chiếu trong một bảng gọn. SLA sử dụng thời gian liên tục 24/7. Các phiếu giữ hạn đã lưu; thay đổi chính sách không tự cập nhật deadline lịch sử. Chính sách đã được tham chiếu được bảo toàn thông số, hỗ trợ truy nguyên thay vì chỉnh sửa hồi tố.'),
('33_quan_ly_tao_sla.png',(588,253,948,650),'Tạo phiên bản chính sách SLA','/manager/sla',
'Hộp thoại tạo chính sách yêu cầu tên, ưu tiên và các thời hạn tính bằng phút. Thời hạn phải dương và thời gian giải quyết không nhỏ hơn thời gian phản hồi. Phiên bản mới được tạo ở trạng thái chưa hiệu lực; việc kích hoạt là thao tác riêng có xác nhận và kiểm tra tính duy nhất của chính sách hiệu lực cho mỗi ưu tiên. Cách tổ chức này giúp Quản lý chuẩn bị chính sách trước khi áp dụng cho các phiếu về sau.'),
('34_quan_ly_bao_cao.png',(550,150,1110,790),'Báo cáo hiệu suất và xu hướng yêu cầu','/manager/reports',
'Báo cáo tập trung vào yêu cầu phát sinh, yêu cầu giải quyết, thời gian phản hồi lần đầu, thời gian giải quyết, tỷ lệ SLA và điểm đánh giá. Bộ lọc thời gian, nhóm và loại hỗ trợ được áp dụng đồng nhất cho các chỉ số và biểu đồ. Thống kê ngày, tuần hoặc tháng được tổng hợp trên toàn bộ dữ liệu phù hợp, không lấy số dòng của trang hiện tại làm tổng. Mốc giải quyết dựa trên sự kiện trạng thái hợp lệ, không dùng thời điểm cập nhật cuối cùng.'),
('35_quan_ly_sla_csat.png',(550,330,1105,657),'Phân tích SLA và mức độ hài lòng khách hàng','/manager/reports',
'Phần SLA phân biệt đúng hạn, quá hạn và trường hợp không đủ dữ liệu; tỷ lệ hoàn thành đúng hạn chỉ dùng các phiếu có deadline hợp lệ trong mẫu tính. Thời gian phản hồi dựa trên phản hồi công khai đầu tiên của Nhân viên hỗ trợ, không tính ghi chú nội bộ hoặc tin nhắn Khách hàng. Phân bố một đến năm sao sử dụng thời điểm khách gửi đánh giá, kèm số lượt để làm rõ quy mô mẫu.'),
('36_quan_ly_hieu_qua_nhom.png',(550,190,1105,508),'Hiệu quả nhóm và các điểm cần chú ý','/manager/reports',
'Bảng nhóm kết hợp khối lượng, số yêu cầu giải quyết và các chỉ số thời gian có căn cứ. Những điểm cần chú ý được rút ra từ dữ liệu tổng hợp, giúp Quản lý nhận biết phiếu trễ hạn hoặc khu vực cần kiểm tra. Khi có chuyển nhóm hoặc chuyển nhân viên, thông tin người phụ trách hiện tại không được diễn giải thành toàn bộ thành tích lịch sử của cá nhân đó.'),
('37_quan_ly_lich_su_hoat_dong.png',(550,345,1105,795),'Lịch sử hoạt động hỗ trợ có phân trang','/manager/reports',
'Lịch sử hoạt động được trình bày theo thời gian, mã phiếu, người thực hiện, loại sự kiện và nội dung tóm tắt. Điều kiện tra cứu được xử lý ở Backend trước phân trang, với tối đa mười sự kiện mỗi trang. Trang Báo cáo còn cung cấp xuất CSV có xử lý ký tự đặc biệt và bảo vệ công thức, cùng giao diện in theo phạm vi báo cáo đã áp dụng; chức năng in sử dụng trình duyệt để người dùng chọn máy in hoặc lưu PDF.')])]

doc=Document(); sec=doc.sections[0]
sec.page_width=Cm(21);sec.page_height=Cm(29.7)
sec.left_margin=Cm(3);sec.right_margin=Cm(2);sec.top_margin=Cm(2.5);sec.bottom_margin=Cm(2)
for name in ['Normal','Title','Heading 1','Heading 2','Heading 3','Caption','Header','Footer']:
 s=doc.styles[name];s.font.name='Times New Roman';s.font.color.rgb=RGBColor(0,0,0);s.font.size=Pt(13)
 for tag in ['ascii','hAnsi','eastAsia','cs']:s.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:'+tag),'Times New Roman')
 for attr in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme','csTheme']:
  s.element.get_or_add_rPr().get_or_add_rFonts().attrib.pop(qn('w:'+attr),None)
 s.paragraph_format.space_after=Pt(6)
normal=doc.styles['Normal'].paragraph_format
normal.line_spacing=1.3;normal.first_line_indent=Cm(1);normal.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
for name,size in [('Title',16),('Heading 1',14),('Heading 2',13),('Heading 3',13)]:
 s=doc.styles[name];s.font.bold=True;s.font.size=Pt(size);s.paragraph_format.first_line_indent=Cm(0);s.paragraph_format.keep_with_next=True;s.paragraph_format.space_before=Pt(10)
for border in list(doc.styles['Title'].element.iter(qn('w:pBdr'))): border.getparent().remove(border)
doc.styles['Caption'].paragraph_format.first_line_indent=Cm(0)
doc.styles['Caption'].paragraph_format.line_spacing=1.1
head=sec.header.paragraphs[0];head.text='Hệ thống quản lý hỗ trợ khách hàng (Helpdesk)';head.style='Header';head.runs[0].italic=True;head.runs[0].font.size=Pt(11)
foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');foot._p.append(fld)
title=doc.add_paragraph('CHƯƠNG 5: LẬP TRÌNH VÀ KIỂM THỬ','Title');title.alignment=WD_ALIGN_PARAGRAPH.CENTER
doc.add_heading('5.1. Lập trình và xây dựng giao diện hệ thống',1)
doc.add_paragraph('Hệ thống Helpdesk được xây dựng để tiếp nhận và theo dõi nhu cầu hỗ trợ khách hàng của doanh nghiệp kinh doanh nội thất. Giao diện React kết nối các API FastAPI và dữ liệu PostgreSQL, tổ chức thành ba không gian làm việc theo vai trò. Phần này trình bày các giao diện tiêu biểu theo luồng từ Khách hàng gửi Phiếu yêu cầu, Nhân viên hỗ trợ xét duyệt và xử lý, đến Quản lý giám sát vận hành và phân tích báo cáo.')
manifest=[]
for section,items in sections:
 doc.add_heading(section,2)
 for file,crop,caption,route,body in items:
  n=len(manifest)+1
  doc.add_heading(caption,3)
  im=Image.open(ROOT/'screenshots'/file)
  if crop: im=im.crop(crop)
  target=FIG/f'{n:02d}.png';im.save(target)
  # At most 16 cm wide and 13 cm high, always preserving the source aspect ratio.
  w=min(16,15*im.width/im.height)
  p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0);p.paragraph_format.line_spacing=1;p.paragraph_format.space_after=Pt(4);p.paragraph_format.keep_with_next=True
  shape=p.add_run().add_picture(str(target),width=Cm(w));shape._inline.docPr.set('descr',caption)
  c=doc.add_paragraph(style='Caption');c.alignment=WD_ALIGN_PARAGRAPH.CENTER;c.add_run('Hình 5.')
  field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'SEQ Hinh \\* ARABIC');r=OxmlElement('w:r');t=OxmlElement('w:t');t.text=str(n);r.append(t);field.append(r);c._p.append(field);c.add_run(': '+caption);c.paragraph_format.keep_with_next=True
  para=doc.add_paragraph(body);para.paragraph_format.keep_together=True
  manifest.append(dict(number=n,file=file,caption=caption,route=route,crop=crop))
doc.add_heading('5.2. Kiểm thử hệ thống',1)
doc.add_paragraph('[Phần kiểm thử hệ thống sẽ được nhóm bổ sung sau khi hoàn thiện kết quả kiểm thử.]')
doc.core_properties.title='Chương 5 Lập trình và Kiểm thử Helpdesk';doc.core_properties.subject='CT285 Hệ thống quản lý sản xuất';doc.core_properties.author='';doc.core_properties.last_modified_by=''
doc.save(ROOT/'Chuong_5_Lap_trinh_va_Kiem_thu_Helpdesk.docx')
(ROOT/'_work'/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
lines=['# Danh sách hình ảnh Chương 5','','Ảnh gốc được giữ nguyên trong `screenshots/`. Word dùng vùng cắt tập trung vào chức năng, không thay đổi nội dung dữ liệu. Các ảnh Tổng quan và Báo cáo dài được chia vùng minh họa để giữ chữ đọc được.','','| Hình | Chức năng | Ảnh gốc | Route | Lý do chọn |','|---|---|---|---|---|']
for x in manifest:lines.append(f"| 5.{x['number']} | {x['caption']} | `{x['file']}` | `{x['route']}` | Minh họa trực tiếp {x['caption'][0].lower()+x['caption'][1:]} |")
lines+=['','## Ảnh gốc bổ sung không chèn vào Word','','Những ảnh dưới đây vẫn được bàn giao, nhưng không dùng trong Word vì trùng nội dung, chứa thông tin liên hệ không cần thiết hoặc chưa lấy trọn khu vực cần minh họa:']
used={x['file'] for x in manifest}
for f in sorted((ROOT/'screenshots').glob('*.png')):
 if f.name not in used:lines.append('- `'+f.name+'`')
(ROOT/'DANH_SACH_HINH_ANH.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(f'Created DOCX with {len(manifest)} figures')
