"""Default isolated security tests; never connect to DB or SMTP."""
from datetime import datetime, timezone
import os
import secrets
import unittest
from unittest.mock import patch
from pydantic import ValidationError
from fastapi.testclient import TestClient
from core.database import ConfigurationError
from core.security import PASSWORD_HASHER
from schemas.auth import ForgotPasswordRequest, ResetPasswordRequest, ChangePasswordRequest
from services import auth_service, password_service
from api.routes import auth
from main import app

ORIGIN={'Origin':'http://localhost:5181'}


class PasswordSecurityTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{'JWT_SECRET_KEY':secrets.token_urlsafe(48),'FRONTEND_ORIGINS':ORIGIN['Origin'],'COOKIE_SECURE':'false'})
        self.env.start();self.addCleanup(self.env.stop)
        self.client=TestClient(app);self.addCleanup(self.client.close)
        auth._password_attempts.clear();auth._attempts.clear()
        self.password='Current passphrase 7 '+secrets.token_urlsafe(12)
        self.new='New passphrase 8 '+secrets.token_urlsafe(12)
        self.token=secrets.token_urlsafe(32)

    def test_validation_and_no_secret_repr(self):
        self.assertEqual(str(ForgotPasswordRequest(email=' A@EXAMPLE.COM ').email),'a@example.com')
        for email in ('bad','a@localhost'):
            with self.assertRaises(ValidationError):ForgotPasswordRequest(email=email)
        for password in ('short','abcdefghijklmnop'):
            with self.assertRaises(ValidationError):ResetPasswordRequest(token=self.token,password=password,password_confirmation=password)
        with self.assertRaises(ValidationError):ChangePasswordRequest(current_password=self.new,password=self.new,password_confirmation=self.new)
        obj=ResetPasswordRequest(token=self.token,password=self.new,password_confirmation=self.new)
        self.assertTrue(self.token not in repr(obj) and self.new not in repr(obj))

    def test_public_response_origin_and_limits(self):
        with patch.object(password_service,'forgot') as forgot:
            self.assertEqual(self.client.post('/api/v1/auth/forgot-password',json={'email':'a@example.com'}).status_code,403)
            forgot.assert_not_called()
            for _ in range(5):
                r=self.client.post('/api/v1/auth/forgot-password',headers=ORIGIN,json={'email':'a@example.com'})
                self.assertEqual(r.json(),{'message':password_service.NEUTRAL})
            self.assertEqual(forgot.call_count,3)
            self.assertEqual(self.client.post('/api/v1/auth/forgot-password',headers=ORIGIN,json={'email':'b@example.com'}).status_code,429)

    def test_reset_origin_no_auto_login_and_safe_validation_response(self):
        body={'token':self.token,'password':self.new,'password_confirmation':self.new}
        with patch.object(password_service,'reset') as reset:
            self.assertEqual(self.client.post('/api/v1/auth/reset-password',json=body).status_code,403)
            reset.assert_not_called()
            r=self.client.post('/api/v1/auth/reset-password',headers=ORIGIN,json=body)
            self.assertEqual(r.status_code,200)
            self.assertTrue(self.token not in r.text and self.new not in r.text)
            self.assertIn('Max-Age=0',r.headers['set-cookie'])
        r=self.client.post('/api/v1/auth/reset-password',headers=ORIGIN,json={**body,'password_confirmation':'different'})
        self.assertEqual(r.status_code,422)
        self.assertTrue(self.token not in r.text and self.new not in r.text)

    def test_change_role_session_csrf_and_forbidden_target(self):
        account={'nd_ma':8,'ho_ten':'Fixture','email':'fixture@example.com','mat_khau_hash':PASSWORD_HASHER.hash(self.password),'vai_tro':'KHACH_HANG','trang_thai':'HOAT_DONG','ngay_cap_nhat':datetime.now(timezone.utc)}
        with patch.object(auth_service,'find_account',return_value=account),patch.object(password_service,'change') as change:
            for role in auth_service.ROLES:
                account['vai_tro']=role
                self.assertEqual(self.client.post('/api/v1/auth/login',headers=ORIGIN,json={'email':account['email'],'password':self.password}).status_code,200)
                body={'current_password':self.password,'password':self.new,'password_confirmation':self.new}
                self.assertEqual(self.client.post('/api/v1/auth/change-password',headers=ORIGIN,json=body).status_code,403)
                csrf=self.client.get('/api/v1/auth/csrf').json()['csrf_token']
                headers={**ORIGIN,'X-CSRF-Token':csrf}
                self.assertEqual(self.client.post('/api/v1/auth/change-password',headers=headers,json={**body,'account_id':99}).status_code,422)
                self.assertEqual(self.client.post('/api/v1/auth/change-password',headers=headers,json=body).status_code,200)
                self.assertEqual(change.call_args.args[0],'8')
            account['trang_thai']='KHOA'
            self.assertEqual(self.client.post('/api/v1/auth/change-password',headers=ORIGIN,json=body).status_code,401)

    def test_frontend_url_and_encrypted_transport(self):
        for value in ('','https://evil.invalid@localhost','http://company.example.com','https://example.com/path','https://example.com?x=1','https://example.com#x','//example.com','https://[broken','https://example.com:0'):
            with patch.dict(os.environ,{'EMAIL_FRONTEND_URL':value}):
                with self.assertRaises(ConfigurationError):password_service.frontend_url()
        with patch.dict(os.environ,{'EMAIL_FRONTEND_URL':'http://localhost:5173','COOKIE_SECURE':'true'}):
            with self.assertRaises(ConfigurationError):password_service.frontend_url()
        with patch.dict(os.environ,{'EMAIL_FRONTEND_URL':'https://helpdesk.example.com','COOKIE_SECURE':'true'}):
            self.assertEqual(password_service.frontend_url(),'https://helpdesk.example.com')
        encrypted=password_service.cipher().encrypt(self.token.encode())
        self.assertTrue(self.token.encode() not in encrypted)
        self.assertTrue(password_service.cipher().decrypt(encrypted).decode()==self.token)


if __name__=='__main__':unittest.main()
