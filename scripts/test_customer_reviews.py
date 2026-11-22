r"""Opt-in API integration: uncommitted fixtures, one guarded connection, rollback.

No DDL, SMTP, real account changes or sequence reset. Rating inserts can leave
normal identity gaps. Run: .venv\Scripts\python.exe -X utf8 scripts/test_customer_reviews.py
"""
from contextlib import contextmanager, ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
import os
import secrets
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.rows import dict_row
from core.database import get_connection, database_schema
from core.security import PASSWORD_HASHER
from services import customer_service, auth_service, manager_service, report_service
from main import app


def main():
    assert database_schema() == 'helpdesk'
    origin = {'Origin': 'http://localhost:5173'}
    base = 4_000_000_000_000 + secrets.randbelow(1_000_000_000)
    serial = iter(range(base, base + 1000))
    prefix = 'review-' + secrets.token_hex(6)
    password = secrets.token_urlsafe(24)
    hashed = PASSWORD_HASHER.hash(password)
    checks = []
    def check(ok, label):
        assert ok, label
        checks.append(label)
        print('PASS', label)
    with get_connection() as conn:
        def counts():
            return tuple(conn.execute(f"SELECT count(*),md5(COALESCE(string_agg(md5(to_jsonb(r)::text),'' ORDER BY md5(to_jsonb(r)::text)),'')) FROM helpdesk.{t} r").fetchone()
                         for t in ['nguoi_dung','phieu_ho_tro','danh_gia','lich_su_trang_thai','lich_su_phan_cong'])
        before = counts()
        conn.rollback()
        with conn.transaction(force_rollback=True):
            conn.execute("SET LOCAL lock_timeout='5s'")
            def insert(table, **values):
                conn.execute(sql.SQL('INSERT INTO {} ({}) OVERRIDING SYSTEM VALUE VALUES ({})').format(
                    sql.Identifier('helpdesk',table),sql.SQL(',').join(map(sql.Identifier,values)),
                    sql.SQL(',').join(sql.Placeholder() for _ in values)), list(values.values()))
            @contextmanager
            def guarded():
                assert conn.info.transaction_status.name == 'INTRANS'
                with conn.transaction():
                    yield conn
            with ExitStack() as patches:
                patches.enter_context(patch.object(customer_service,'get_connection',guarded))
                patches.enter_context(patch.object(auth_service,'get_connection',guarded))
                patches.enter_context(patch('psycopg.connect',side_effect=AssertionError('Unexpected independent DB connection')))
                patches.enter_context(patch.dict(os.environ, {'FRONTEND_ORIGINS':origin['Origin']}))
                def account(role):
                    uid=next(serial)
                    insert('nguoi_dung',nd_ma=uid,ho_ten=prefix,email=f'{prefix}-{uid}@example.invalid',mat_khau_hash=hashed,vai_tro=role)
                    insert('khach_hang' if role=='KHACH_HANG' else 'nhan_vien',nd_ma=uid)
                    return uid
                owner, other, employee = account('KHACH_HANG'), account('KHACH_HANG'), account('NHAN_VIEN')
                states=dict(conn.execute('SELECT ma,tt_ma FROM helpdesk.trang_thai').fetchall())
                priority=conn.execute('SELECT mdut_ma FROM helpdesk.muc_do_uu_tien LIMIT 1').fetchone()[0]
                now=datetime.now(timezone.utc)
                def ticket(status='DA_DONG', customer=owner, rejected=False, closed_by_owner=True, prior='DA_GIAI_QUYET'):
                    tid=next(serial)
                    insert('phieu_ho_tro',phieu_ma=tid,khach_hang_ma=customer,nhan_vien_phu_trach_ma=employee,
                           mdut_ma=priority,tt_ma=states[status],tieu_de=f'{prefix} sofa {tid}',mo_ta='Review fixture',
                           ngay_tao=now-timedelta(days=1),ngay_dong=now if status=='DA_DONG' else None,
                           ket_thuc_loai='TU_CHOI_YEU_CAU' if rejected else None)
                    insert('lich_su_phan_cong',pc_ma=next(serial),phieu_ma=tid,nhan_vien_ma=employee,bat_dau=now-timedelta(hours=3))
                    insert('lich_su_trang_thai',ls_ma=next(serial),phieu_ma=tid,tt_moi_ma=states['DA_GIAI_QUYET'],nguoi_thay_doi_ma=employee,thoi_diem=now-timedelta(hours=1))
                    insert('lich_su_trang_thai',ls_ma=next(serial),phieu_ma=tid,tt_cu_ma=states[prior],tt_moi_ma=states[status],
                           nguoi_thay_doi_ma=customer if closed_by_owner else employee,thoi_diem=now)
                    return tid
                eligible=[ticket() for _ in range(6)]
                foreign=ticket(customer=other)
                invalid=[ticket(rejected=True,prior='MOI'),ticket(closed_by_owner=False),ticket(prior='MOI'),
                         ticket(status='DA_HUY',prior='MOI'),ticket(status='MOI',prior='DANG_XU_LY'),
                         ticket(status='DANG_XU_LY',prior='MOI'),ticket(status='TAM_DUNG',prior='DANG_XU_LY')]
                client=TestClient(app)
                try:
                    login=client.post('/api/v1/auth/login',headers=origin,json={'email':f'{prefix}-{owner}@example.invalid','password':password})
                    check(login.status_code==200,'fixture login')
                    headers={**origin,'X-CSRF-Token':client.get('/api/v1/auth/csrf').json()['csrf_token']}
                    def rate(tid, body=None, h=headers):
                        return client.post(f'/api/v1/customer/tickets/{tid}/rating',headers=h,json=body or {'stars':4,'comment':'Fixture feedback'})
                    def listing(**params):
                        response=client.get('/api/v1/customer/reviews',params=params)
                        assert response.status_code==200,response.text
                        return response.json()
                    check(client.get('/api/v1/customer/reviews?page_size=5').status_code==200,'review endpoint schema')
                    p1,p2=listing(),listing(page=2)
                    check(len(p1['items'])==5 and len(p2['items'])==1 and p1['total']==6,'backend pagination 5+1 and eligible-only')
                    check(p1['completed']==p1['pending']+p1['reviewed']==6,'global summary partition')
                    check(p1['items'][0]['employee_source']=='history','employee resolved from assignment history')
                    check(rate(eligible[0],h=origin).status_code==403,'CSRF required')
                    check(rate(eligible[0],h={**headers,'Origin':'http://untrusted.invalid'}).status_code==403,'untrusted Origin denied')
                    check(rate(foreign).status_code==404,'other owner rating denied')
                    check(client.get(f'/api/v1/customer/tickets/{foreign}').status_code==404,'other owner detail denied')
                    check(all(rate(t).status_code==409 for t in invalid),'rejected/cancelled/non-customer/non-resolved close denied')
                    check(rate(eligible[0],{'stars':0}).status_code==422 and rate(eligible[0],{'stars':6}).status_code==422,'rating bounds')
                    check(rate(eligible[0],{'stars':3,'comment':'x'*2001}).status_code==422,'comment length')
                    def report():
                        with conn.cursor(row_factory=dict_row) as cur:
                            manager_service.execute(cur,report_service.ANALYTICS_SQL,
                                (now-timedelta(days=2),now+timedelta(days=1),None,None,None,None))
                            return cur.fetchone()['metrics']
                    report_before=report()
                    check(rate(eligible[0]).status_code==201,'real rating insert in rollback fixture')
                    report_after=report()
                    check(report_after['ratings']==report_before['ratings']+1 and
                          abs(float(report_after['rating_avg'])*report_after['ratings']-
                              float(report_before['rating_avg'] or 0)*report_before['ratings']-4)<0.0001,
                          'existing Manager CSAT aggregate includes the same stored rating')
                    check(rate(eligible[0]).status_code==409,'duplicate blocked')
                    check(conn.execute('SELECT count(*) FROM helpdesk.danh_gia WHERE phieu_ma=%s',(eligible[0],)).fetchone()[0]==1,'one stored rating')
                    updated=listing()
                    check(updated['pending']==5 and updated['reviewed']==1 and all(i['stars'] is None for i in updated['items']),'pending sorted before reviewed; totals refreshed')
                    check(listing(review_status='reviewed',stars=4)['total']==1,'review status/star filters before pagination')
                    check(listing(stars=5)['total']==0,'unrated not treated as zero stars')
                    check(listing(search=f'#HT-{eligible[0]}')['total']==1,'ticket code search')
                    check(listing(search="' OR 1=1 --")['total']==0,'parameterized search')
                    detail=client.get(f'/api/v1/customer/tickets/{eligible[0]}').json()
                    check(detail['rating']['stars']==4,'existing detail reads same rating')
                    check(client.get('/api/v1/customer/reviews?stars=6').status_code==422,'query validation')
                    resolved=ticket(status='DA_GIAI_QUYET',prior='DANG_XU_LY')
                    check(rate(resolved).status_code==409,'resolved ticket cannot be rated before customer confirmation')
                    closed=client.post(f'/api/v1/customer/tickets/{resolved}/close',json={},headers=headers)
                    check(closed.status_code==200 and listing()['completed']==7 and
                          client.get(f'/api/v1/customer/tickets/{resolved}').json()['can_rate'],
                          'existing close workflow makes ticket eligible for both rating entry points')
                    employee_client=TestClient(app)
                    employee_client.post('/api/v1/auth/login',headers=origin,json={'email':f'{prefix}-{employee}@example.invalid','password':password})
                    check(employee_client.get('/api/v1/customer/reviews').status_code==403,'staff role denied');employee_client.close()
                    anon=TestClient(app)
                    check(anon.get('/api/v1/customer/reviews').status_code==401,'anonymous denied');anon.close()
                finally:
                    client.close()
        check(counts()==before,'fixtures rolled back; existing row fingerprints and counts unchanged')
        conn.rollback()
    print(f'{len(checks)} checks passed; no DDL, no SMTP; normal rating identity gaps possible.')


if __name__ == '__main__':
    main()
