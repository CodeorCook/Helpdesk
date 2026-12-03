"""Per-account receipts for internal messages. No customer routes or message contents."""
from contextlib import contextmanager
from fastapi import HTTPException
from psycopg import sql
from core.database import database_schema
from services import staff_service as staff, manager_service as manager


def execute(cur, statement, params=()):
    cur.execute(sql.SQL(statement).format(**{
        name: sql.Identifier(database_schema(), name)
        for name in ('tin_nhan', 'phieu_ho_tro', 'nguoi_dung', 'internal_message_read')
    }), params)


def available(cur):
    cur.execute('SELECT to_regclass(%s) IS NOT NULL available',
                (sql.Identifier(database_schema(), 'internal_message_read').as_string(cur),))
    return cur.fetchone()['available']


@contextmanager
def cursor(role, user_id, mutation=False):
    if role == 'staff':
        with staff.staff_cursor(user_id, mutation=mutation) as cur:
            yield cur
    elif role == 'manager':
        with manager.manager_cursor(user_id, mutation=mutation) as (cur, _):
            yield cur
    else:
        raise HTTPException(403, 'Không có quyền truy cập kênh nội bộ.')


def received(role):
    # Managers each receive employee messages; staff receive management replies.
    return 'QUAN_TRI_VIEN' if role == 'staff' else 'NHAN_VIEN'


def unread(role, user_id):
    with cursor(role, user_id) as cur:
        if not available(cur):
            return dict(available=False, total=None, items=[],
                        message='Cần áp dụng migration 009 để theo dõi tin nội bộ chưa đọc.')
        condition = ' AND p.nhan_vien_phu_trach_ma=%s' if role == 'staff' else ''
        params = [user_id, received(role), user_id]
        if role == 'staff': params.append(user_id)
        execute(cur, '''SELECT m.phieu_ma::text ticket_id,count(*) count
            FROM {tin_nhan} m JOIN {phieu_ho_tro} p USING(phieu_ma)
            JOIN {nguoi_dung} n ON n.nd_ma=m.nguoi_gui_ma
            WHERE m.la_ghi_chu_noi_bo AND m.nguoi_gui_ma<>%s AND n.vai_tro=%s
            AND NOT EXISTS(SELECT 1 FROM {internal_message_read} r
                WHERE r.user_id=%s AND r.message_id=m.tn_ma)''' + condition +
            ' GROUP BY m.phieu_ma', params)
        items = cur.fetchall()
        return dict(available=True, total=sum(item['count'] for item in items), items=items, message=None)


def mark_read(role, user_id, ticket_id, message_ids):
    with cursor(role, user_id, mutation=True) as cur:
        if role == 'staff':
            ticket = staff.row(cur, user_id, ticket_id, lock=True)
            if ticket['assigned_id'] != str(user_id):
                raise HTTPException(409, 'Phiếu không còn được phân công cho bạn.')
        else:
            manager.ticket_row(cur, ticket_id, lock=True)
        if not available(cur):
            raise HTTPException(503, 'Cần áp dụng migration 009 để lưu trạng thái đọc nội bộ.')
        execute(cur, '''INSERT INTO {internal_message_read}(user_id,message_id)
            SELECT %s,m.tn_ma FROM {tin_nhan} m
            JOIN {nguoi_dung} n ON n.nd_ma=m.nguoi_gui_ma
            WHERE m.phieu_ma=%s AND m.tn_ma=ANY(%s::bigint[])
              AND m.la_ghi_chu_noi_bo AND m.nguoi_gui_ma<>%s AND n.vai_tro=%s
            ON CONFLICT DO NOTHING''', (user_id, ticket_id, message_ids, user_id, received(role)))
