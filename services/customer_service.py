from contextlib import contextmanager
from datetime import datetime, time, timedelta, timezone
import os
import secrets

from fastapi import HTTPException
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.errors import UniqueViolation

from core.database import ConfigurationError, database_schema, get_connection
from core.uploads import safe_path, validate_file
from schemas.customer import TicketCreate
from core.sla import attach_sla
from core.coordination import lock_operations
from core.audit import record
from services.email_service import enqueue

TABLES = ("nguoi_dung", "khach_hang", "phieu_ho_tro", "loai_ho_tro", "muc_do_uu_tien", "trang_thai", "lich_su_trang_thai", "lich_su_phan_cong", "tin_nhan", "tep_dinh_kem", "danh_gia", "chinh_sach_sla")


def execute(cur, statement, params=()):
    identifiers = {name: sql.Identifier(database_schema(), name) for name in TABLES}
    cur.execute(sql.SQL(statement).format(**identifiers), params)


@contextmanager
def customer_cursor(user_id,lock_user=False,coordinate=False):
    with get_connection() as conn:
        with conn.transaction():
            with conn.cursor(row_factory=dict_row) as cur:
                if coordinate:
                    lock_operations(cur)
                execute(cur, "SELECT k.nd_ma FROM {khach_hang} k JOIN {nguoi_dung} n USING(nd_ma) WHERE k.nd_ma=%s AND n.vai_tro='KHACH_HANG' AND n.trang_thai='HOAT_DONG' "+('FOR UPDATE OF n' if lock_user else 'FOR SHARE OF n'), (user_id,))
                if cur.fetchone() is None:
                    raise HTTPException(409, "Tài khoản thiếu hồ sơ Khách hàng hoặc không còn hoạt động đúng vai trò. Vui lòng làm mới hoặc liên hệ Quản lý.")
                yield cur


TICKET_VIEW = """SELECT p.phieu_ma::text AS id,p.tieu_de AS title,p.mo_ta AS description,
    p.sla_ma::text AS sla_id,s.ten AS sla_name,p.han_phan_hoi AS response_due,p.han_xu_ly AS resolution_due,
    p.ngay_phan_hoi_dau AS first_response_at,
    COALESCE(to_jsonb(p)->'yeu_cau_goc'->>'_sla_phase',CASE WHEN t.ma='MOI' THEN 'legacy' ELSE 'official' END) AS sla_phase,
    p.ht_ma::text AS type_id,l.ten AS type_name,t.ma AS status,
    CASE WHEN to_jsonb(p)->>'ket_thuc_loai'='TU_CHOI_YEU_CAU' THEN 'Đã đóng – Nhân viên từ chối' ELSE t.ten END AS status_label,
    to_jsonb(p)->>'ket_thuc_loai' AS termination_kind,u.ten AS priority,
    p.ngay_tao AS created_at,p.ngay_cap_nhat AS updated_at,p.ngay_dong AS closed_at,n.ho_ten AS assigned_to,
    (t.ma='MOI' AND p.nhan_vien_phu_trach_ma IS NULL AND NOT EXISTS(
        SELECT 1 FROM {lich_su_phan_cong} a WHERE a.phieu_ma=p.phieu_ma)) AS can_modify,
    CASE WHEN to_jsonb(p)->>'ket_thuc_loai'='TU_CHOI_YEU_CAU' THEN p.ly_do_dong
        WHEN t.ma='DA_HUY' THEN (SELECT h.ghi_chu FROM {lich_su_trang_thai} h
        WHERE h.phieu_ma=p.phieu_ma AND h.tt_moi_ma=p.tt_ma AND h.nguoi_thay_doi_ma=p.khach_hang_ma
        ORDER BY h.thoi_diem DESC,h.ls_ma DESC LIMIT 1)
        WHEN t.ma='DA_DONG' THEN p.ly_do_dong END AS end_reason,
    (t.ma='DA_DONG' AND COALESCE((SELECT h.nguoi_thay_doi_ma=p.khach_hang_ma
        FROM {lich_su_trang_thai} h WHERE h.phieu_ma=p.phieu_ma AND h.tt_moi_ma=p.tt_ma
        ORDER BY h.thoi_diem DESC,h.ls_ma DESC LIMIT 1),false)) AS closed_by_customer
    FROM {phieu_ho_tro} p JOIN {trang_thai} t ON t.tt_ma=p.tt_ma
    JOIN {muc_do_uu_tien} u ON u.mdut_ma=p.mdut_ma LEFT JOIN {loai_ho_tro} l ON l.ht_ma=p.ht_ma
    LEFT JOIN {chinh_sach_sla} s ON s.sla_ma=p.sla_ma
    LEFT JOIN {nguoi_dung} n ON n.nd_ma=p.nhan_vien_phu_trach_ma """


def ticket_row(cur, user_id, ticket_id):
    execute(cur, TICKET_VIEW + " WHERE p.phieu_ma=%s AND p.khach_hang_ma=%s", (ticket_id, user_id))
    row = cur.fetchone()
    if row is None:
        raise HTTPException(404, "Không tìm thấy phiếu hỗ trợ.")
    # Reuse exactly the staff SLA display rules; never recalculate saved deadlines.
    from services.staff_service import sla
    row['sla_state'] = sla(row)
    return row


def catalog(user_id, kind):
    with customer_cursor(user_id) as cur:
        if kind == "types":
            execute(cur, "SELECT ht_ma::text AS id,ten AS name FROM {loai_ho_tro} WHERE dang_hoat_dong ORDER BY ht_ma")
        else:
            execute(cur, "SELECT tt_ma::text AS id,ten AS name,ma AS code FROM {trang_thai} ORDER BY tt_ma")
        return cur.fetchall()


def create_ticket(user_id, body: TicketCreate):
    with customer_cursor(user_id) as cur:
        return create_ticket_in_transaction(cur, user_id, body)


def create_ticket_in_transaction(cur, user_id, body: TicketCreate):
    """Caller must own a customer_cursor transaction; keeps ticket/history/SLA atomic."""
    execute(cur, "SELECT ht_ma FROM {loai_ho_tro} WHERE ht_ma=%s AND dang_hoat_dong FOR SHARE", (body.type_id,))
    if cur.fetchone() is None:
        raise HTTPException(422, "Loại hỗ trợ không hợp lệ hoặc đã ngừng sử dụng.")
    try:
        order = int(os.getenv("DEFAULT_PRIORITY_ORDER", "2"))
    except ValueError as exc:
        raise ConfigurationError("DEFAULT_PRIORITY_ORDER phải là số thứ tự ưu tiên hợp lệ.") from exc
    execute(cur, "SELECT mdut_ma FROM {muc_do_uu_tien} WHERE thu_tu=%s", (order,))
    priority = cur.fetchone()
    if priority is None:
        raise ConfigurationError("Thiếu mức ưu tiên mặc định trong danh mục.")
    execute(cur, "SELECT tt_ma FROM {trang_thai} WHERE ma=%s", ("MOI",))
    status = cur.fetchone()
    if status is None:
        raise ConfigurationError("Thiếu trạng thái MOI trong danh mục.")
    execute(cur, """INSERT INTO {phieu_ho_tro} (khach_hang_ma,nguon_tao,mdut_ma,ht_ma,tt_ma,tieu_de,mo_ta)
        VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING phieu_ma""",
        (user_id, "KHACH_HANG", priority["mdut_ma"], body.type_id, status["tt_ma"], body.title, body.description))
    ticket_id = cur.fetchone()["phieu_ma"]
    add_history(cur, ticket_id, None, status["tt_ma"], user_id)
    attach_sla(cur,ticket_id,provisional=True)
    enqueue(cur, ticket_id, "created")
    return ticket_row(cur, user_id, ticket_id)


def add_history(cur, ticket_id, old_status, new_status, user_id):
    execute(cur, """INSERT INTO {lich_su_trang_thai} (phieu_ma,tt_cu_ma,tt_moi_ma,nguoi_thay_doi_ma)
        VALUES (%s,%s,%s,%s)""", (ticket_id, old_status, new_status, user_id))


def overview(user_id):
    with customer_cursor(user_id) as cur:
        execute(cur, """SELECT count(*) AS total,
            count(*) FILTER(WHERE t.ma IN ('MOI','DANG_XU_LY','TAM_DUNG')) AS active,
            count(*) FILTER(WHERE t.ma='DA_GIAI_QUYET') AS resolved,
            count(*) FILTER(WHERE t.ma='DA_DONG') AS closed
            FROM {phieu_ho_tro} p JOIN {trang_thai} t USING(tt_ma) WHERE p.khach_hang_ma=%s""", (user_id,))
        return cur.fetchone()


def list_tickets(user_id, search, type_id, status, from_date, to_date, page, page_size):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(422, "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")
    conditions = ["p.khach_hang_ma=%s"]
    params = [user_id]
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append("p.tieu_de ILIKE %s")
        params.append("%" + escaped + "%")
    if type_id is not None:
        conditions.append("p.ht_ma=%s")
        params.append(type_id)
    if status:
        conditions.append("t.ma=%s")
        params.append(status)
    vn = timezone(timedelta(hours=7))
    if from_date:
        conditions.append("p.ngay_tao >= %s")
        params.append(datetime.combine(from_date, time.min, vn))
    if to_date:
        conditions.append("p.ngay_tao < %s")
        params.append(datetime.combine(to_date, time.min, vn) + timedelta(days=1))
    where = " WHERE " + " AND ".join(conditions)
    with customer_cursor(user_id) as cur:
        execute(cur, "SELECT count(*) AS count FROM {phieu_ho_tro} p JOIN {trang_thai} t USING(tt_ma)" + where, params)
        count = cur.fetchone()["count"]
        execute(cur, TICKET_VIEW + where + " ORDER BY p.ngay_cap_nhat DESC,p.phieu_ma DESC LIMIT %s OFFSET %s", params + [page_size, (page-1)*page_size])
        return {"items":cur.fetchall(), "total":count, "page":page, "page_size":page_size}


def detail(user_id, ticket_id):
    with customer_cursor(user_id) as cur:
        ticket = ticket_row(cur, user_id, ticket_id)
        execute(cur, """SELECT m.tn_ma::text AS id,m.noi_dung AS content,n.ho_ten AS sender,
            m.nguoi_gui_ma=%s AS from_customer,m.thoi_gian AS created_at
            FROM {tin_nhan} m JOIN {nguoi_dung} n ON n.nd_ma=m.nguoi_gui_ma
            WHERE m.phieu_ma=%s AND m.la_ghi_chu_noi_bo=false ORDER BY m.thoi_gian DESC,m.tn_ma DESC LIMIT 201""", (user_id, ticket_id))
        messages = cur.fetchall()
        ticket["messages_truncated"] = len(messages)>200
        ticket["messages"] = list(reversed(messages[:200]))
        execute(cur, """SELECT tep_ma::text AS id,ten AS name,mime_type,kich_thuoc_byte AS size,ngay_tai_len AS created_at
            FROM {tep_dinh_kem} WHERE phieu_ma=%s ORDER BY tep_ma""", (ticket_id,))
        ticket["attachments"] = cur.fetchall()
        execute(cur, """SELECT old.ten AS previous,new.ten AS current,h.thoi_diem AS created_at
            FROM {lich_su_trang_thai} h LEFT JOIN {trang_thai} old ON old.tt_ma=h.tt_cu_ma
            JOIN {trang_thai} new ON new.tt_ma=h.tt_moi_ma WHERE h.phieu_ma=%s ORDER BY h.thoi_diem,h.ls_ma""", (ticket_id,))
        ticket["history"] = cur.fetchall()
        execute(cur, "SELECT so_sao AS stars,nhan_xet AS comment,ngay_tao AS created_at FROM {danh_gia} WHERE phieu_ma=%s AND khach_hang_ma=%s", (ticket_id,user_id))
        ticket["rating"] = cur.fetchone()
        execute(cur, REVIEW_BASE + " SELECT id FROM eligible WHERE id=%s", (user_id, str(ticket_id)))
        ticket['can_rate'] = cur.fetchone() is not None
        return ticket


def locked_ticket(cur, user_id, ticket_id):
    execute(cur, """SELECT p.phieu_ma,p.tt_ma,p.ht_ma,t.ma,to_jsonb(p)->>'ket_thuc_loai' AS termination_kind FROM {phieu_ho_tro} p JOIN {trang_thai} t USING(tt_ma)
        WHERE p.phieu_ma=%s AND p.khach_hang_ma=%s FOR UPDATE OF p""", (ticket_id,user_id))
    row = cur.fetchone()
    if row is None:
        raise HTTPException(404, "Không tìm thấy phiếu hỗ trợ.")
    return row


def require_pending_request(cur, user_id, ticket_id, action):
    ticket = locked_ticket(cur, user_id, ticket_id)
    if not ticket_row(cur, user_id, ticket_id)["can_modify"]:
        raise HTTPException(409, f"Yêu cầu đã được tiếp nhận hoặc không còn ở trạng thái Mới, không thể {action}. Vui lòng làm mới.")
    return ticket


def edit_ticket(user_id, ticket_id, body):
    with customer_cursor(user_id, coordinate=True) as cur:
        current = require_pending_request(cur, user_id, ticket_id, "sửa")
        execute(cur, "SELECT 1 FROM {loai_ho_tro} WHERE ht_ma=%s AND (dang_hoat_dong OR ht_ma=%s) FOR SHARE", (body.type_id,current["ht_ma"]))
        if cur.fetchone() is None:
            raise HTTPException(422, "Loại hỗ trợ không còn hoạt động.")
        execute(cur, """UPDATE {phieu_ho_tro}
            SET tieu_de=%s,mo_ta=%s,nhom_ma=CASE WHEN ht_ma IS DISTINCT FROM %s THEN NULL ELSE nhom_ma END,
                ht_ma=%s,ngay_cap_nhat=clock_timestamp() WHERE phieu_ma=%s""",
            (body.title, body.description, body.type_id, body.type_id, ticket_id))
        result = ticket_row(cur, user_id, ticket_id)
    record(user_id, "customer.ticket.edit", ticket_id)
    return result


def cancel_ticket(user_id, ticket_id, body):
    with customer_cursor(user_id, coordinate=True) as cur:
        ticket = require_pending_request(cur, user_id, ticket_id, "hủy")
        execute(cur, "SELECT tt_ma FROM {trang_thai} WHERE ma='DA_HUY'")
        target = cur.fetchone()
        if target is None:
            raise ConfigurationError("Thiếu trạng thái DA_HUY trong danh mục.")
        execute(cur, "UPDATE {phieu_ho_tro} SET tt_ma=%s,ngay_cap_nhat=clock_timestamp() WHERE phieu_ma=%s",
                (target["tt_ma"], ticket_id))
        execute(cur, """INSERT INTO {lich_su_trang_thai}
            (phieu_ma,tt_cu_ma,tt_moi_ma,nguoi_thay_doi_ma,ghi_chu)
            VALUES (%s,%s,%s,%s,%s)""", (ticket_id, ticket["tt_ma"], target["tt_ma"], user_id, body.reason))
        enqueue(cur, ticket_id, "cancelled", body.reason)
        return ticket_row(cur, user_id, ticket_id)


def require_interactive(ticket):
    if ticket["ma"] not in ("MOI", "DANG_XU_LY", "TAM_DUNG"):
        raise HTTPException(409, "Phiếu đã giải quyết hoặc kết thúc; không thể thêm trao đổi hay tệp.")


def send_message(user_id, ticket_id, body):
    with customer_cursor(user_id) as cur:
        require_interactive(locked_ticket(cur,user_id,ticket_id))
        execute(cur,"""INSERT INTO {tin_nhan} (phieu_ma,nguoi_gui_ma,noi_dung,la_ghi_chu_noi_bo)
            VALUES (%s,%s,%s,false) RETURNING tn_ma::text AS id,noi_dung AS content,thoi_gian AS created_at""", (ticket_id,user_id,body.content))
        message = cur.fetchone()
        execute(cur, "SELECT ho_ten FROM {nguoi_dung} WHERE nd_ma=%s", (user_id,))
        message.update(sender=cur.fetchone()["ho_ten"],from_customer=True)
        execute(cur, "UPDATE {phieu_ho_tro} SET ngay_cap_nhat=now() WHERE phieu_ma=%s", (ticket_id,))
        return message


def insert_attachment(cur, ticket_id, user_id, name, key, mime, size):
    execute(cur,"""INSERT INTO {tep_dinh_kem} (phieu_ma,nguoi_tai_len_ma,ten,duong_dan,mime_type,kich_thuoc_byte)
        VALUES (%s,%s,%s,%s,%s,%s) RETURNING tep_ma::text AS id,ten AS name,mime_type,kich_thuoc_byte AS size,ngay_tai_len AS created_at""", (ticket_id,user_id,name,key,mime,size))
    return cur.fetchone()


def upload_attachment(user_id, ticket_id, name, declared_mime, content):
    path = None
    created = False
    try:
        with customer_cursor(user_id) as cur:
            require_interactive(locked_ticket(cur,user_id,ticket_id))
            extension,mime = validate_file(name,declared_mime,content)
            execute(cur, "SELECT count(*) AS count FROM {tep_dinh_kem} WHERE phieu_ma=%s", (ticket_id,))
            if cur.fetchone()["count"] >= 20:
                raise HTTPException(409, "Mỗi phiếu được đính kèm tối đa 20 tệp.")
            key = secrets.token_hex(16)+extension
            path = safe_path(key)
            with path.open("xb") as output:
                created = True
                output.write(content)
            return insert_attachment(cur,ticket_id,user_id,name,key,mime,len(content))
    except BaseException:
        if created and path is not None:
            path.unlink(missing_ok=True)
        raise


def download_attachment(user_id, ticket_id, attachment_id):
    with customer_cursor(user_id) as cur:
        ticket_row(cur,user_id,ticket_id)
        execute(cur,"SELECT ten,duong_dan FROM {tep_dinh_kem} WHERE tep_ma=%s AND phieu_ma=%s", (attachment_id,ticket_id))
        record = cur.fetchone()
        if record is None:
            raise HTTPException(404, "Không tìm thấy tệp.")
        path = safe_path(record["duong_dan"])
        if not path.is_file():
            raise HTTPException(404, "Không tìm thấy tệp.")
        return path, record["ten"]


def close_ticket(user_id, ticket_id, body):
    with customer_cursor(user_id) as cur:
        ticket_row(cur,user_id,ticket_id)
        raise HTTPException(409, 'Khách hàng không cần xác nhận đóng phiếu. Nhân viên hỗ trợ sẽ hoàn tất phiếu.')


def rate_ticket(user_id, ticket_id, body):
    try:
        with customer_cursor(user_id) as cur:
            locked_ticket(cur,user_id,ticket_id)
            if body.complete:
                raise HTTPException(409, 'Đánh giá không được đóng phiếu. Vui lòng đánh giá sau khi Nhân viên hoàn tất.')
            execute(cur, REVIEW_BASE + " SELECT id FROM eligible WHERE id=%s", (user_id, str(ticket_id)))
            if cur.fetchone() is None:
                raise HTTPException(409, "Chỉ có thể đánh giá phiếu đã hoàn tất hỗ trợ và đóng bình thường.")
            execute(cur,"""INSERT INTO {danh_gia} (phieu_ma,khach_hang_ma,so_sao,nhan_xet) VALUES (%s,%s,%s,%s)
                RETURNING so_sao AS stars,nhan_xet AS comment,ngay_tao AS created_at""", (ticket_id,user_id,body.stars,body.comment))
            return cur.fetchone()
    except UniqueViolation as exc:
        raise HTTPException(409, "Phiếu này đã được đánh giá. Không thể gửi đánh giá lần hai.") from exc


# A normal close follows resolution, by the customer (legacy) or assigned employee.
# Reuse this predicate for both the list and the existing rating mutation.
REVIEW_BASE = """WITH eligible AS (
 SELECT p.phieu_ma::text AS id,p.tieu_de AS title,l.ten AS type_name,
 COALESCE(agent.ho_ten,current_agent.ho_ten) AS employee,
 CASE WHEN agent.ho_ten IS NOT NULL THEN 'history' ELSE 'current' END AS employee_source,
 closed.thoi_diem AS completed_at,d.so_sao AS stars,d.nhan_xet AS comment,d.ngay_tao AS rated_at
 FROM {phieu_ho_tro} p JOIN {trang_thai} t ON t.tt_ma=p.tt_ma
 JOIN LATERAL (SELECT h.* FROM {lich_su_trang_thai} h WHERE h.phieu_ma=p.phieu_ma
   AND h.tt_moi_ma=p.tt_ma ORDER BY h.thoi_diem DESC,h.ls_ma DESC LIMIT 1) closed ON true
 JOIN {trang_thai} previous ON previous.tt_ma=closed.tt_cu_ma
 LEFT JOIN {loai_ho_tro} l ON l.ht_ma=p.ht_ma
 LEFT JOIN {danh_gia} d ON d.phieu_ma=p.phieu_ma AND d.khach_hang_ma=p.khach_hang_ma
 LEFT JOIN LATERAL (SELECT h.thoi_diem FROM {lich_su_trang_thai} h
   JOIN {trang_thai} s ON s.tt_ma=h.tt_moi_ma WHERE h.phieu_ma=p.phieu_ma
   AND s.ma='DA_GIAI_QUYET' AND h.thoi_diem<=closed.thoi_diem
   ORDER BY h.thoi_diem DESC,h.ls_ma DESC LIMIT 1) resolved ON true
 LEFT JOIN LATERAL (SELECT n.ho_ten FROM {lich_su_phan_cong} a JOIN {nguoi_dung} n ON n.nd_ma=a.nhan_vien_ma
   WHERE a.phieu_ma=p.phieu_ma AND a.bat_dau<=resolved.thoi_diem
   AND (a.ket_thuc IS NULL OR a.ket_thuc>=resolved.thoi_diem)
   ORDER BY a.bat_dau DESC,a.pc_ma DESC LIMIT 1) agent ON true
 LEFT JOIN {nguoi_dung} current_agent ON current_agent.nd_ma=p.nhan_vien_phu_trach_ma
 WHERE p.khach_hang_ma=%s AND t.ma='DA_DONG' AND previous.ma='DA_GIAI_QUYET'
 AND (closed.nguoi_thay_doi_ma=p.khach_hang_ma OR EXISTS (
   SELECT 1 FROM {lich_su_phan_cong} a WHERE a.phieu_ma=p.phieu_ma
   AND a.nhan_vien_ma=closed.nguoi_thay_doi_ma AND a.bat_dau<=closed.thoi_diem
   AND (a.ket_thuc IS NULL OR a.ket_thuc>=closed.thoi_diem)))
 AND COALESCE(to_jsonb(p)->>'ket_thuc_loai','') NOT IN ('TU_CHOI_YEU_CAU','KHACH_HANG_HUY')
) """


def list_reviews(user_id, search='', review_status=None, stars=None, page=1, page_size=5):
    with customer_cursor(user_id) as cur:
        # One SQL statement gives counts and rows the same PostgreSQL snapshot.
        execute(cur, REVIEW_BASE + """, filtered AS (
          SELECT * FROM eligible WHERE (%s='' OR title ILIKE %s)
          AND (%s::text IS NULL OR (%s='reviewed')=(stars IS NOT NULL))
          AND (%s::int IS NULL OR stars=%s)
        ), paged AS (SELECT * FROM filtered ORDER BY (stars IS NOT NULL),
          CASE WHEN stars IS NULL THEN completed_at ELSE rated_at END DESC,id::bigint DESC LIMIT %s OFFSET %s)
        SELECT (SELECT count(*) FROM filtered) AS total,
          (SELECT count(*) FROM eligible) AS completed,
          (SELECT count(*) FROM eligible WHERE stars IS NULL) AS pending,
          (SELECT count(*) FROM eligible WHERE stars IS NOT NULL) AS reviewed,
          COALESCE((SELECT jsonb_agg(to_jsonb(paged) ORDER BY (stars IS NOT NULL),
             CASE WHEN stars IS NULL THEN completed_at ELSE rated_at END DESC,id::bigint DESC) FROM paged),'[]'::jsonb) AS items
        """, (user_id,search,f'%{search}%',review_status,review_status,stars,stars,page_size,(page-1)*page_size))
        return dict(cur.fetchone(),page=page,page_size=page_size)


def profile(user_id):
    with customer_cursor(user_id) as cur:
        execute(cur,"SELECT ho_ten AS name,email,so_dien_thoai AS phone,gioi_tinh AS gender FROM {nguoi_dung} WHERE nd_ma=%s", (user_id,))
        return cur.fetchone()


def update_profile(user_id, body, account_version):
    values = body.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(422, "Chọn thông tin hồ sơ cần cập nhật.")
    columns = {"name":"ho_ten", "phone":"so_dien_thoai", "gender":"gioi_tinh"}
    assignments = [sql.SQL("{}=%s").format(sql.Identifier(columns[key])) for key in values]
    with customer_cursor(user_id,lock_user=True) as cur:
        query = sql.SQL("UPDATE {} SET {},ngay_cap_nhat=GREATEST(clock_timestamp(), ngay_cap_nhat + interval '1 microsecond') WHERE nd_ma=%s AND ngay_cap_nhat=%s RETURNING ho_ten AS name,email,so_dien_thoai AS phone,gioi_tinh AS gender,ngay_cap_nhat").format(
            sql.Identifier(database_schema(),"nguoi_dung"),sql.SQL(",").join(assignments))
        cur.execute(query,[*values.values(),user_id,datetime.fromisoformat(account_version)])
        profile = cur.fetchone()
        if profile is None:
            raise HTTPException(401, "Phiên đã hết hiệu lực. Vui lòng đăng nhập lại.")
        return profile
