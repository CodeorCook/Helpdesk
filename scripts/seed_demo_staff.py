"""Preview by default; opt-in local demo employee seed. Never update old rows or send mail."""
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from psycopg.rows import dict_row
from psycopg import sql
from core.database import get_connection, database_schema
from core.coordination import lock_operations
from core.security import PASSWORD_HASHER

GROUPS = [(9, 'Tư vấn và đơn hàng'), (13, 'Bảo hành và bảo trì'),
          (15, 'Chất lượng và đổi trả'), (161, 'Test nhóm mới'),
          (12, 'Giao hàng và lắp đặt'), (208, 'Test 2611')]


def safety(cur, local_demo):
    if not local_demo:
        raise RuntimeError('Explicit --local-demo acknowledgement is required.')
    if os.getenv('DB_HOST', 'localhost').lower() not in ('localhost', '127.0.0.1', '::1'):
        raise RuntimeError('Only a local demo DB host is allowed.')
    if os.getenv('COOKIE_SECURE', 'false').lower() != 'false':
        raise RuntimeError('Secure/deployed configuration: seed refused.')
    for key in ('ENV', 'ENVIRONMENT', 'APP_ENV'):
        value = os.getenv(key, '').strip().lower()
        if value and value not in ('dev', 'development', 'demo', 'local', 'test', 'testing'):
            raise RuntimeError('Non-demo environment setting: seed refused.')
    cur.execute('SELECT current_database() db,host(inet_server_addr()) address')
    target=cur.fetchone()
    if target['db'] != 'DB_HELPDESK' or database_schema() != 'helpdesk' or not target['address'] or not ipaddress.ip_address(target['address']).is_loopback:
        raise RuntimeError('Unexpected database/schema/server: seed refused.')
    cur.execute("SELECT 1 FROM pg_event_trigger WHERE evtenabled<>'D'")
    if cur.fetchone():raise RuntimeError('Unexpected DDL event triggers: stop for review.')
    cur.execute("SELECT 1 FROM pg_trigger WHERE NOT tgisinternal AND tgenabled<>'D' AND tgrelid IN ('helpdesk.nguoi_dung'::regclass,'helpdesk.nhan_vien'::regclass,'helpdesk.thanh_vien_nhom'::regclass)")
    if cur.fetchone():raise RuntimeError('Unexpected triggers on seed targets: stop for review.')
    cur.execute("SELECT indexname,indexdef FROM pg_indexes WHERE schemaname='helpdesk' AND indexname IN ('uq_nguoi_dung_email_lower','uq_thanh_vien_nhom_nhan_vien')")
    indexes={r['indexname']:r['indexdef'] for r in cur.fetchall()}
    if len(indexes)!=2 or any('UNIQUE INDEX' not in definition for definition in indexes.values()):
        raise RuntimeError('Required unique email/single-group protection is missing.')


def plan(cur):
    result=[]
    for gid,expected in GROUPS:
        cur.execute('SELECT ten,dang_hoat_dong FROM helpdesk.nhom_ho_tro WHERE nhom_ma=%s FOR SHARE',(gid,))
        group=cur.fetchone()
        if not group or group['ten']!=expected or not group['dang_hoat_dong']:
            raise RuntimeError('A target group is missing, renamed or inactive; stop for review.')
        cur.execute("""SELECT count(*) n FROM helpdesk.thanh_vien_nhom m
            JOIN helpdesk.nhan_vien v ON v.nd_ma=m.nhan_vien_ma
            JOIN helpdesk.nguoi_dung n ON n.nd_ma=v.nd_ma
            WHERE m.nhom_ma=%s AND n.vai_tro='NHAN_VIEN' AND n.trang_thai='HOAT_DONG'""",(gid,))
        count=cur.fetchone()['n']
        result.append(dict(group_id=gid,group_name=expected,before=count,needed=max(0,6-count)))
    return result


def fingerprint(cur, table, key, old_ids=None):
    where=sql.SQL(' WHERE nd_ma=ANY(%s)') if old_ids is not None else sql.SQL('')
    statement=sql.SQL('SELECT to_jsonb(t)::text value FROM {} t{} ORDER BY {}').format(
        sql.Identifier('helpdesk',table),where,sql.Identifier(key))
    cur.execute(statement,(old_ids,) if old_ids is not None else ())
    digest=hashlib.sha256()
    for row in cur:digest.update(row['value'].encode());digest.update(b'\n')
    return digest.digest()


def seed(apply=False,local_demo=False):
    result=None
    with get_connection() as conn, conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET LOCAL lock_timeout='5s'")
        cur.execute("SET LOCAL statement_timeout='120s'")
        safety(cur,local_demo)
        lock_operations(cur)
        if apply:
            cur.execute('LOCK TABLE helpdesk.nguoi_dung,helpdesk.nhan_vien,helpdesk.thanh_vien_nhom IN SHARE ROW EXCLUSIVE MODE')
        allocation=plan(cur)
        cur.execute('SELECT nd_ma FROM helpdesk.nguoi_dung ORDER BY nd_ma')
        old_ids=[r['nd_ma'] for r in cur.fetchall()]
        protected=[('nguoi_dung','nd_ma',old_ids),('nhan_vien','nd_ma',old_ids),
                   ('phieu_ho_tro','phieu_ma',None),('nhom_ho_tro','nhom_ma',None),
                   ('xu_ly_mac_dinh','ht_ma',None),('lich_su_phan_cong','pc_ma',None)]
        before=[fingerprint(cur,*spec) for spec in protected] if apply else []
        cur.execute('SELECT nhom_ma,nhan_vien_ma,ngay_tham_gia FROM helpdesk.thanh_vien_nhom ORDER BY nhom_ma,nhan_vien_ma')
        old_members=cur.fetchall()
        cur.execute('SELECT lower(email) email FROM helpdesk.nguoi_dung')
        used={r['email'] for r in cur.fetchall()}
        accounts=[];number=1;verified=0
        for group in allocation:
            group['added']=0;group['emails']=[]
            for _ in range(group['needed']):
                while f'nhanvien{number:02d}@gmail.com' in used:number+=1
                email=f'nhanvien{number:02d}@gmail.com';name=f'Nhân viên {number:02d}'
                if apply:
                    # Derive only in memory. Never output/store a plaintext credential or its hash.
                    encoded=PASSWORD_HASHER.hash(email.partition('@')[0])
                    if not encoded.startswith('$argon2id$'):raise RuntimeError('Unexpected password hash algorithm.')
                    if not PASSWORD_HASHER.verify(encoded,email.partition('@')[0]):raise RuntimeError('Hash verification failed.')
                    verified+=1
                    cur.execute("""INSERT INTO helpdesk.nguoi_dung(ho_ten,email,mat_khau_hash,vai_tro,trang_thai)
                        VALUES(%s,%s,%s,'NHAN_VIEN','HOAT_DONG') RETURNING nd_ma""",(name,email,encoded))
                    uid=cur.fetchone()['nd_ma']
                    cur.execute('INSERT INTO helpdesk.nhan_vien(nd_ma) VALUES(%s)',(uid,))
                    cur.execute('INSERT INTO helpdesk.thanh_vien_nhom(nhom_ma,nhan_vien_ma) VALUES(%s,%s)',(group['group_id'],uid))
                    group['added']+=1
                else:uid=None
                accounts.append(dict(number=number,email=email,name=name,group_id=group['group_id'],group_name=group['group_name'],status='HOAT_DONG',id=uid))
                group['emails'].append(email);used.add(email);number+=1
            group['after']=group['before']+group['added']
        if apply:
            if before!=[fingerprint(cur,*spec) for spec in protected]:raise RuntimeError('Protected existing data changed; rolling back.')
            cur.execute('SELECT nhom_ma,nhan_vien_ma,ngay_tham_gia FROM helpdesk.thanh_vien_nhom WHERE nhan_vien_ma=ANY(%s) ORDER BY nhom_ma,nhan_vien_ma',(old_ids,))
            if cur.fetchall()!=old_members:raise RuntimeError('Existing memberships changed; rolling back.')
            for person in accounts:
                cur.execute("""SELECT n.email,n.ho_ten,n.vai_tro,n.trang_thai,n.mat_khau_hash,
                    array_agg(m.nhom_ma) groups FROM helpdesk.nguoi_dung n
                    JOIN helpdesk.nhan_vien v USING(nd_ma)
                    JOIN helpdesk.thanh_vien_nhom m ON m.nhan_vien_ma=n.nd_ma
                    WHERE n.nd_ma=%s GROUP BY n.nd_ma""",(person['id'],))
                row=cur.fetchone()
                if not row or row['groups']!=[person['group_id']] or row['vai_tro']!='NHAN_VIEN' or row['trang_thai']!='HOAT_DONG' or row['email']!=person['email'] or row['ho_ten']!=person['name'] or not row['mat_khau_hash'].startswith('$argon2id$'):
                    raise RuntimeError('New account verification failed; rolling back.')
                if not PASSWORD_HASHER.verify(row['mat_khau_hash'],person['email'].partition('@')[0]):
                    raise RuntimeError('Stored credential verification failed; rolling back.')
            if any(group['needed'] for group in plan(cur)):raise RuntimeError('A group is still below target; rolling back.')
            cur.execute('SELECT count(*) n FROM helpdesk.nguoi_dung')
            if cur.fetchone()['n']!=len(old_ids)+len(accounts):raise RuntimeError('Unexpected account count; rolling back.')
        result=dict(database='DB_HELPDESK',schema='helpdesk',mode='apply' if apply else 'preview',
                    committed=False,old_user_count=len(old_ids),created=len(accounts) if apply else 0,
                    planned=len(accounts),links_created=len(accounts) if apply else 0,hashes_verified=verified,
                    protected_data_unchanged=apply,groups=allocation,accounts=accounts)
    # Only report COMMIT after the connection/transaction context has exited successfully.
    result['committed']=apply
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--local-demo',action='store_true')
    args=parser.parse_args()
    try:print(json.dumps(seed(args.apply,args.local_demo),ensure_ascii=False,indent=2))
    except Exception as exc:
        # Database exception text may include a row with a hash: never print it.
        print('Seed failed; uncommitted changes rolled back. Error type: '+type(exc).__name__,file=sys.stderr)
        if isinstance(exc,RuntimeError):print(str(exc),file=sys.stderr)
        sys.exit(1)
