"""Opt-in PostgreSQL/API/SMTP tests in a NEW disposable database, never DB_HELPDESK.

Run: .venv/Scripts/python.exe scripts/test_password_recovery.py --isolated-database
Only this generated database is migrated and dropped. No network email leaves localhost.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import secrets
import socketserver
import sys
import threading
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from psycopg import sql, connect
from psycopg.rows import dict_row
from fastapi.testclient import TestClient
from core.database import get_connection
from core.security import PASSWORD_HASHER, COOKIE_NAME, verify_password
from services import password_service as service, auth_service
from api.routes import auth as routes
from main import app

ORIGIN={'Origin':'http://localhost:5181'}
NEW='A long new passphrase 7 '


class LocalSMTP(socketserver.StreamRequestHandler):
    def handle(self):
        def reply(text): self.wfile.write((text+'\r\n').encode()); self.wfile.flush()
        reply('220 isolated-smtp')
        while line:=self.rfile.readline():
            command=line.decode().strip()
            verb=command.split(' ',1)[0].upper()
            self.server.commands.append(verb)
            if verb in ('EHLO','HELO'): reply('250-isolated\r\n250 AUTH PLAIN')
            elif command.upper().startswith('AUTH PLAIN '):
                parts=base64.b64decode(command.split(' ',2)[2]).split(b'\0')
                valid=parts[-2:]==[self.server.username.encode(),self.server.password.encode()]
                self.server.authenticated=valid
                reply('235 authenticated' if valid else '535 invalid')
            elif verb in ('MAIL','RCPT','RSET'): reply('250 OK')
            elif verb=='DATA':
                reply('354 data');data=b''
                while (line:=self.rfile.readline())!=b'.\r\n':
                    if not line: return
                    data+=line
                self.server.messages.append(data);reply('250 accepted')
            elif verb=='QUIT': reply('221 bye');return
            else: reply('250 OK')


class PasswordDatabaseTests(unittest.TestCase):
    def setUp(self):
        routes._attempts.clear();routes._password_attempts.clear()
        self.password='Existing passphrase 7 '+secrets.token_urlsafe(16)
        self.next=NEW+secrets.token_urlsafe(16)
        with get_connection() as conn:
            assert conn.info.dbname.startswith('helpdesk_password_test_')
            conn.execute('DELETE FROM helpdesk.account_email_outbox')
            conn.execute('DELETE FROM helpdesk.password_reset_token')
            conn.execute('DELETE FROM helpdesk.nguoi_dung')
            for i,role in enumerate(['KHACH_HANG','NHAN_VIEN','QUAN_TRI_VIEN'],1):
                conn.execute("INSERT INTO helpdesk.nguoi_dung VALUES (%s,'Fixture',%s,%s,%s,'HOAT_DONG',clock_timestamp())",(i,f'fixture{i}@example.com',PASSWORD_HASHER.hash(self.password),role))
        self.client=TestClient(app)
        self.addCleanup(self.client.close)

    def account(self,id=1):
        with get_connection() as conn,conn.cursor(row_factory=dict_row) as cur:
            cur.execute('SELECT * FROM helpdesk.nguoi_dung WHERE nd_ma=%s',(id,));return cur.fetchone()

    def login(self,id=1):
        return self.client.post('/api/v1/auth/login',headers=ORIGIN,json={'email':f'fixture{id}@example.com','password':self.password})

    def token(self):
        service.forgot('fixture1@example.com')
        with get_connection() as conn,conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM helpdesk.account_email_outbox WHERE event='password_reset' ORDER BY created_at DESC LIMIT 1")
            row=cur.fetchone()
            value=service.cipher().decrypt(bytes(row['encrypted_token'])).decode()
            assert value not in str(row)  # never display secrets in assertion errors
            return value

    def reset(self,token):
        return self.client.post('/api/v1/auth/reset-password',headers=ORIGIN,json={'token':token,'password':self.next,'password_confirmation':self.next})

    def change(self,current=None,extra=None):
        csrf=self.client.get('/api/v1/auth/csrf').json()['csrf_token']
        return self.client.post('/api/v1/auth/change-password',headers={**ORIGIN,'X-CSRF-Token':csrf},json={'current_password':current or self.password,'password':self.next,'password_confirmation':self.next,**(extra or {})})

    def test_forgot_uniform_unknown_locked_and_normalized_email(self):
        with get_connection() as c:c.execute("UPDATE helpdesk.nguoi_dung SET trang_thai='KHOA' WHERE nd_ma=2")
        responses=[self.client.post('/api/v1/auth/forgot-password',headers=ORIGIN,json={'email':e}) for e in [' FIXTURE1@example.com ','absent@example.com','fixture2@example.com']]
        self.assertEqual([r.status_code for r in responses],[200]*3)
        self.assertTrue(all(r.json()=={'message':service.NEUTRAL} for r in responses))
        with get_connection() as c:self.assertEqual(c.execute('SELECT count(*) FROM helpdesk.password_reset_token').fetchone()[0],1)
        self.assertTrue(verify_password(self.password,self.account()['mat_khau_hash']))

    def test_reset_single_use_password_and_session_revocation(self):
        self.assertEqual(self.login().status_code,200)
        cookie=self.client.cookies.get(COOKIE_NAME)
        token=self.token();self.assertEqual(self.reset(token).status_code,200)
        self.assertEqual(self.client.get('/api/v1/auth/me').status_code,401)
        self.client.cookies.set(COOKIE_NAME,cookie,path='/api/v1')
        self.assertEqual(self.client.get('/api/v1/auth/me').status_code,401)
        self.assertEqual(self.login().status_code,401)
        self.assertEqual(self.reset(token).status_code,400)
        self.assertTrue(verify_password(self.next,self.account()['mat_khau_hash']))
        with get_connection() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM helpdesk.account_email_outbox WHERE event='password_changed'").fetchone()[0],1)
            self.assertEqual(c.execute('SELECT count(*) FROM helpdesk.account_email_outbox WHERE encrypted_token IS NOT NULL').fetchone()[0],0)
        self.assertEqual(self.client.post('/api/v1/auth/login',headers=ORIGIN,json={'email':'fixture1@example.com','password':self.next}).status_code,200)

    def test_invalid_expired_and_locked_tokens(self):
        self.assertEqual(self.reset(secrets.token_urlsafe(32)).status_code,400)
        token=self.token()
        with get_connection() as c:c.execute("UPDATE helpdesk.password_reset_token SET created_at=clock_timestamp()-interval '31 minutes',expires_at=clock_timestamp()-interval '1 second'")
        self.assertEqual(self.reset(token).status_code,400)
        with get_connection() as c:
            c.execute("UPDATE helpdesk.password_reset_token SET expires_at=clock_timestamp()+interval '30 minutes'")
            c.execute("UPDATE helpdesk.nguoi_dung SET trang_thai='KHOA' WHERE nd_ma=1")
        self.assertEqual(self.reset(token).status_code,400)
        self.assertEqual(self.account()['trang_thai'],'KHOA')
        self.assertTrue(verify_password(self.password,self.account()['mat_khau_hash']))

    def test_reissue_revokes_old_and_concurrent_issuance_cooldown(self):
        old=self.token()
        with get_connection() as c:c.execute("UPDATE helpdesk.password_reset_token SET created_at=created_at-interval '2 minutes'")
        with ThreadPoolExecutor(2) as pool:list(pool.map(lambda _:service.forgot('fixture1@example.com'),range(2)))
        self.assertEqual(self.reset(old).status_code,400)
        with get_connection() as c:self.assertEqual(c.execute('SELECT count(*) FROM helpdesk.password_reset_token WHERE used_at IS NULL').fetchone()[0],1)

    def test_same_token_concurrency_exactly_one_success(self):
        token=self.token()
        # No TestClient lifespan: never start a real outbox worker in tests.
        def send(_):
            client=TestClient(app)
            try:return client.post('/api/v1/auth/reset-password',headers=ORIGIN,json={'token':token,'password':self.next,'password_confirmation':self.next}).status_code
            finally:client.close()
        with ThreadPoolExecutor(2) as pool:statuses=list(pool.map(send,range(2)))
        self.assertEqual(sorted(statuses),[200,400])

    def test_change_all_roles_wrong_password_csrf_and_old_cookie(self):
        for i in (1,2,3):
            self.assertEqual(self.login(i).status_code,200)
            old=self.client.cookies.get(COOKIE_NAME)
            body={'current_password':self.password,'password':self.next,'password_confirmation':self.next}
            self.assertEqual(self.client.post('/api/v1/auth/change-password',headers=ORIGIN,json=body).status_code,403)
            self.assertEqual(self.change('wrong-password').status_code,400)
            self.assertTrue(verify_password(self.password,self.account(i)['mat_khau_hash']))
            self.assertEqual(self.change().status_code,200)
            self.client.cookies.set(COOKIE_NAME,old,path='/api/v1')
            self.assertEqual(self.client.get('/api/v1/auth/me').status_code,401)
            self.assertTrue(verify_password(self.next,self.account(i)['mat_khau_hash']))
            self.client.cookies.clear()

    def test_validation_origin_and_no_secret_in_response(self):
        token=self.token()
        for body in [{'token':token,'password':'short','password_confirmation':'short'},{'token':token,'password':self.next,'password_confirmation':'different'}]:
            r=self.client.post('/api/v1/auth/reset-password',headers=ORIGIN,json=body)
            self.assertEqual(r.status_code,422);self.assertTrue(token not in r.text and self.next not in r.text)
        self.assertEqual(self.client.post('/api/v1/auth/reset-password',headers={'Origin':'https://evil.invalid'},json={'token':token,'password':self.next,'password_confirmation':self.next}).status_code,403)
        self.assertEqual(self.client.post('/api/v1/auth/forgot-password',json={'email':'fixture1@example.com'}).status_code,403)
        self.login();self.next=self.password
        self.assertEqual(self.change().status_code,422)
        self.assertEqual(self.change(extra={'account_id':2}).status_code,422)

    def test_rate_limits_neutral_suppression(self):
        for _ in range(5):
            r=self.client.post('/api/v1/auth/forgot-password',headers=ORIGIN,json={'email':'absent@example.com'})
            self.assertEqual(r.status_code,200);self.assertEqual(r.json()['message'],service.NEUTRAL)
        self.assertEqual(self.client.post('/api/v1/auth/forgot-password',headers=ORIGIN,json={'email':'absent@example.com'}).status_code,429)

    def test_transaction_rolls_back_on_queue_failure(self):
        token=self.token()
        with patch.object(service,'enqueue',side_effect=RuntimeError('isolated queue failure')):
            with self.assertRaises(RuntimeError):self.reset(token)
        self.assertTrue(verify_password(self.password,self.account()['mat_khau_hash']))
        self.assertEqual(self.reset(token).status_code,200)

    def test_real_local_smtp_auth_delivery_and_envelope_erasure(self):
        token=self.token()
        self.assertTrue(service.deliver_next(service.smtp_settings()))
        self.assertTrue(SINK.authenticated, SINK.commands)
        self.assertTrue(bool(SINK.messages))
        from email import message_from_bytes, policy
        msg=message_from_bytes(SINK.messages[-1],policy=policy.default)
        text=msg.get_body(preferencelist=('plain',)).get_content()
        self.assertTrue('/reset-password#token=' in text and token in text)
        self.assertTrue('30' in text)
        with get_connection() as c:self.assertEqual(c.execute('SELECT count(*) FROM helpdesk.account_email_outbox WHERE encrypted_token IS NOT NULL').fetchone()[0],0)
        self.assertEqual(self.reset(token).status_code,200)
        self.assertTrue(service.deliver_next(service.smtp_settings()))
        notice=message_from_bytes(SINK.messages[-1],policy=policy.default).get_body(preferencelist=('plain',)).get_content()
        self.assertTrue(token not in notice and self.next not in notice and self.password not in notice)

    def test_smtp_failure_does_not_undo_password_change(self):
        self.login();self.assertEqual(self.change().status_code,200)
        with patch.object(service.smtplib,'SMTP',side_effect=OSError('isolated transport failure')):
            self.assertTrue(service.deliver_next(service.smtp_settings()))
        self.assertTrue(verify_password(self.next,self.account()['mat_khau_hash']))
        with get_connection() as c:self.assertEqual(c.execute('SELECT state FROM helpdesk.account_email_outbox').fetchone()[0],'pending')


def run(test_name=None):
    global SINK
    name='helpdesk_password_test_'+uuid4().hex
    assert re.fullmatch(r'helpdesk_password_test_[0-9a-f]{32}',name)
    with get_connection() as source:
        parameters=source.info.get_parameters()
    parameters['password']=os.environ['DB_PASSWORD']
    parameters['dbname']='postgres'
    admin=connect(**parameters,autocommit=True)
    created=False
    SINK=socketserver.ThreadingTCPServer(('127.0.0.1',0),LocalSMTP)
    SINK.username='fixture';SINK.password=secrets.token_urlsafe(24);SINK.authenticated=False;SINK.messages=[];SINK.commands=[]
    thread=threading.Thread(target=SINK.serve_forever,daemon=True);thread.start()
    try:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)));created=True
        with patch.dict(os.environ,{'DB_NAME':name,'DB_SCHEMA':'helpdesk','JWT_SECRET_KEY':secrets.token_urlsafe(48),
            'FRONTEND_ORIGINS':ORIGIN['Origin'],'EMAIL_FRONTEND_URL':'http://localhost:5181','COOKIE_SECURE':'false',
            'SMTP_HOST':'127.0.0.1','SMTP_PORT':str(SINK.server_address[1]),'SMTP_FROM':'helpdesk@example.com',
            'SMTP_USER':SINK.username,'SMTP_PASSWORD':SINK.password,'SMTP_USE_TLS':'false'}),patch.object(service,'record'):
            with get_connection() as conn:
                assert conn.info.dbname==name
                conn.execute('CREATE SCHEMA helpdesk')
                conn.execute('''CREATE TABLE helpdesk.nguoi_dung(nd_ma bigint PRIMARY KEY,ho_ten varchar(100),email varchar(150),mat_khau_hash varchar(255),vai_tro varchar(20),trang_thai varchar(20),ngay_cap_nhat timestamptz)''')
                conn.commit()
                conn.autocommit=True
                conn.execute((Path(__file__).resolve().parents[1]/'docs/migrations/008_password_recovery.sql').read_text(encoding='utf-8'))
            suite=unittest.TestSuite([PasswordDatabaseTests(test_name)]) if test_name else unittest.defaultTestLoader.loadTestsFromTestCase(PasswordDatabaseTests)
            result=unittest.TextTestRunner(verbosity=2).run(suite)
            return result.wasSuccessful()
    finally:
        SINK.shutdown();SINK.server_close();thread.join()
        if created:
            # Never terminate arbitrary connections or DROP the configured source database.
            admin.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(name)))
            print('Disposable password-test database removed.')
        admin.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--isolated-database',action='store_true');parser.add_argument('--test',choices=unittest.defaultTestLoader.getTestCaseNames(PasswordDatabaseTests));args=parser.parse_args()
    if not args.isolated_database:parser.error('Explicit --isolated-database required; no live database mutations.')
    raise SystemExit(0 if run(args.test) else 1)
