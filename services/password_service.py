"""Account password lifecycle; token verification and password writes are atomic."""
import base64
from contextlib import contextmanager, suppress
from email.message import EmailMessage
from email.headerregistry import Address
from html import escape
import hashlib
import hmac
import ipaddress
import logging
import os
import secrets
import smtplib
import ssl
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from psycopg import sql
from psycopg.rows import dict_row
from core.audit import record
from core.database import ConfigurationError, get_connection
from core.security import PASSWORD_HASHER, account_session_version, signing_key, verify_password
from services.email_service import table, smtp_settings

log = logging.getLogger('uvicorn.error.helpdesk.password')
NEUTRAL = 'Nếu email tồn tại và đủ điều kiện, hướng dẫn đặt lại mật khẩu sẽ được gửi đến hộp thư của bạn.'
INVALID = 'Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn. Vui lòng yêu cầu liên kết mới.'


def require_schema(cur):
    for name in ('password_reset_token', 'account_email_outbox'):
        cur.execute('SELECT to_regclass(%s) present', (table(name).as_string(cur),))
        if cur.fetchone()['present'] is None:
            raise ConfigurationError('Chức năng mật khẩu cần migration 008_password_recovery.sql được duyệt và áp dụng.')


@contextmanager
def cursor():
    with get_connection() as conn, conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        require_schema(cur)
        yield cur


def cipher():
    # Separate encryption purpose from JWT signing; rotation invalidates queued reset envelopes.
    key = hmac.new(signing_key().encode(), b'helpdesk:password-mail:v1', hashlib.sha256).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def frontend_url():
    value = os.getenv('EMAIL_FRONTEND_URL', '').strip().rstrip('/')
    try:
        parsed = urlsplit(value)
    except ValueError:
        raise ConfigurationError('EMAIL_FRONTEND_URL không hợp lệ.') from None
    if parsed.scheme not in ('https', 'http') or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('', '/') or any(c.isspace() for c in value) or '\\' in value:
        raise ConfigurationError('EMAIL_FRONTEND_URL cần là origin Frontend hợp lệ, không có path/query/fragment.')
    try:
        local = ipaddress.ip_address(parsed.hostname).is_loopback
    except ValueError:
        local = parsed.hostname.rstrip('.').lower() == 'localhost'
    # Production is identified by secure session cookies. Never mail a localhost link there.
    production = os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
    if (production and (local or parsed.scheme != 'https')) or (not local and parsed.scheme != 'https'):
        raise ConfigurationError('Email khôi phục khi triển khai cần URL Frontend HTTPS công khai, không dùng localhost.')
    try:
        if parsed.port is not None and not 1 <= parsed.port <= 65535:
            raise ValueError()
    except ValueError:
        raise ConfigurationError('EMAIL_FRONTEND_URL có cổng không hợp lệ.') from None
    return value


def enqueue(cur, account_id, event, digest=None, token=None):
    cur.execute(sql.SQL('INSERT INTO {} (id,account_id,event,reset_digest,encrypted_token) VALUES (%s,%s,%s,%s,%s)').format(table('account_email_outbox')),
                (uuid4(), account_id, event, digest, cipher().encrypt(token.encode()) if token else None))


def revoke(cur, account_id):
    cur.execute(sql.SQL('UPDATE {} SET used_at=COALESCE(used_at,clock_timestamp()) WHERE account_id=%s AND used_at IS NULL').format(table('password_reset_token')), (account_id,))
    cur.execute(sql.SQL("UPDATE {} SET encrypted_token=NULL,state=CASE WHEN state='pending' THEN 'cancelled' ELSE state END WHERE account_id=%s AND event='password_reset'").format(table('account_email_outbox')), (account_id,))


def forgot(email):
    # Validate deployment settings uniformly before looking up an account.
    frontend_url()
    try:
        settings = smtp_settings()
    except ValueError:
        raise ConfigurationError('Cấu hình SMTP chưa hợp lệ cho chức năng khôi phục.') from None
    if settings is None:
        raise ConfigurationError('Chức năng khôi phục chưa có cấu hình SMTP.')
    with cursor() as cur:
        cur.execute(sql.SQL('SELECT nd_ma,ngay_cap_nhat,trang_thai FROM {} WHERE lower(email)=lower(%s) ORDER BY nd_ma FOR UPDATE').format(table('nguoi_dung')), (email.strip(),))
        accounts = cur.fetchmany(2)
        if len(accounts) != 1 or accounts[0]['trang_thai'] != 'HOAT_DONG':
            return
        account = accounts[0]
        # Account row lock serializes issuance across processes, without changing the password/session.
        cur.execute(sql.SQL("SELECT 1 FROM {} WHERE account_id=%s AND created_at>clock_timestamp()-interval '1 minute' LIMIT 1").format(table('password_reset_token')), (account['nd_ma'],))
        if cur.fetchone():
            return
        revoke(cur, account['nd_ma'])
        token = secrets.token_urlsafe(32)
        digest = hashlib.sha256(token.encode()).hexdigest()
        cur.execute(sql.SQL("INSERT INTO {} (digest,account_id,account_version,expires_at) VALUES (%s,%s,%s,clock_timestamp()+interval '30 minutes')").format(table('password_reset_token')),
                    (digest, account['nd_ma'], account_session_version(account['ngay_cap_nhat'])))
        enqueue(cur, account['nd_ma'], 'password_reset', digest, token)


def locked_account(cur, account_id):
    cur.execute(sql.SQL('SELECT nd_ma,mat_khau_hash,trang_thai,ngay_cap_nhat FROM {} WHERE nd_ma=%s FOR UPDATE').format(table('nguoi_dung')), (account_id,))
    return cur.fetchone()


def write_password(cur, account, password):
    if verify_password(password, account['mat_khau_hash']):
        raise HTTPException(400, 'Mật khẩu mới phải khác mật khẩu hiện tại.')
    cur.execute(sql.SQL("UPDATE {} SET mat_khau_hash=%s,ngay_cap_nhat=GREATEST(clock_timestamp(),ngay_cap_nhat+interval '1 microsecond') WHERE nd_ma=%s").format(table('nguoi_dung')),
                (PASSWORD_HASHER.hash(password), account['nd_ma']))
    revoke(cur, account['nd_ma'])
    enqueue(cur, account['nd_ma'], 'password_changed')


def reset(body):
    digest = hashlib.sha256(body.token.encode()).hexdigest()
    with cursor() as cur:
        # Account first, then token, same lock order as issuance/change.
        cur.execute(sql.SQL('SELECT account_id FROM {} WHERE digest=%s').format(table('password_reset_token')), (digest,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(400, INVALID)
        account = locked_account(cur, row['account_id'])
        cur.execute(sql.SQL('SELECT *,expires_at>clock_timestamp() valid FROM {} WHERE digest=%s FOR UPDATE').format(table('password_reset_token')), (digest,))
        token = cur.fetchone()
        if not account or account['trang_thai'] != 'HOAT_DONG' or not token or token['used_at'] or not token['valid'] or token['account_version'] != account_session_version(account['ngay_cap_nhat']):
            raise HTTPException(400, INVALID)
        write_password(cur, account, body.password)
    record(account['nd_ma'], 'password.reset', account['nd_ma'])


def change(account_id, version, body):
    with cursor() as cur:
        account = locked_account(cur, account_id)
        if not account or account['trang_thai'] != 'HOAT_DONG' or account_session_version(account['ngay_cap_nhat']) != version:
            raise HTTPException(401, 'Phiên đã hết hiệu lực. Vui lòng đăng nhập lại.')
        if not verify_password(body.current_password, account['mat_khau_hash']):
            raise HTTPException(400, 'Mật khẩu hiện tại không chính xác.')
        write_password(cur, account, body.password)
    record(account_id, 'password.changed', account_id)


def build_message(item, settings):
    msg = EmailMessage()
    msg['From'] = Address(display_name=settings.sender_name, addr_spec=settings.sender)
    msg['To'] = item['email']
    msg['Message-ID'] = f"<helpdesk-security-{item['id']}@{settings.sender.rsplit('@',1)[-1]}>"
    if item['event'] == 'password_reset':
        token = cipher().decrypt(bytes(item['encrypted_token']), ttl=1800).decode()
        link = frontend_url() + '/reset-password#token=' + token
        msg['Subject'] = 'Helpdesk – Yêu cầu đặt lại mật khẩu'
        text = f'Chúng tôi nhận được yêu cầu đặt lại mật khẩu. Liên kết có hiệu lực 30 phút từ lúc yêu cầu.\n\n{link}\n\nNếu không yêu cầu, bạn có thể bỏ qua email này.'
        html = f'<p>Chúng tôi nhận được yêu cầu đặt lại mật khẩu.</p><p><a href="{escape(link,quote=True)}">Đặt lại mật khẩu</a></p><p>Liên kết có hiệu lực 30 phút từ lúc yêu cầu. Nếu không yêu cầu, bạn có thể bỏ qua email này.</p>'
    else:
        msg['Subject'] = 'Helpdesk – Mật khẩu tài khoản đã được thay đổi'
        when = item['created_at'].astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).strftime('%d/%m/%Y %H:%M:%S')
        text = f'Mật khẩu tài khoản đã được thay đổi lúc {when} (giờ Việt Nam). Nếu không thực hiện, vui lòng liên hệ Quản lý ngay.'
        html = '<p>' + escape(text) + '</p>'
    msg.set_content('Xin chào,\n\n' + text)
    msg.add_alternative('<h2>Helpdesk Nội thất</h2><p>Xin chào,</p>' + html, subtype='html')
    return msg


def deliver_next(settings):
    # Share the existing lifespan, SMTP configuration and retry semantics; no startup DDL.
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute('SELECT to_regclass(%s) present', (table('account_email_outbox').as_string(cur),))
        if not cur.fetchone()['present']:
            return False
        # Interrupted delivery is not automatically retried: SMTP may already have accepted it.
        cur.execute(sql.SQL("UPDATE {} SET state='uncertain',encrypted_token=NULL WHERE state='sending' AND claimed_at<clock_timestamp()-interval '2 minutes'").format(table('account_email_outbox')))
        cur.execute(sql.SQL("""UPDATE {} o SET state='cancelled',encrypted_token=NULL FROM {} t
            WHERE o.reset_digest=t.digest AND o.state='pending' AND (t.used_at IS NOT NULL OR t.expires_at<=clock_timestamp())""").format(table('account_email_outbox'),table('password_reset_token')))
        cur.execute(sql.SQL("""WITH next AS (SELECT id FROM {} WHERE state='pending' AND next_attempt<=clock_timestamp()
            ORDER BY next_attempt,id LIMIT 1 FOR UPDATE SKIP LOCKED)
            UPDATE {} o SET state='sending',attempts=attempts+1,claimed_at=clock_timestamp()
            FROM next WHERE o.id=next.id RETURNING o.*""").format(table('account_email_outbox'), table('account_email_outbox')))
        item = cur.fetchone()
        if not item:
            return False
        cur.execute(sql.SQL('SELECT email,trang_thai,ngay_cap_nhat FROM {} WHERE nd_ma=%s').format(table('nguoi_dung')), (item['account_id'],))
        account = cur.fetchone()
        item.update(account or {})
        if item['event'] == 'password_reset':
            cur.execute(sql.SQL('SELECT used_at IS NULL AND expires_at>clock_timestamp() AND account_version=%s valid FROM {} WHERE digest=%s').format(table('password_reset_token')), (account_session_version(account['ngay_cap_nhat']),item['reset_digest']))
            token = cur.fetchone()
            eligible = account and account['trang_thai'] == 'HOAT_DONG' and token and token['valid'] and item['encrypted_token']
        else:
            eligible = account is not None
    state, attempting, smtp = 'failed', False, None
    try:
        if not eligible:
            state = 'cancelled'
        else:
            message = build_message(item, settings)
            smtp = smtplib.SMTP(settings.host, settings.port, timeout=10)
            if settings.starttls:
                smtp.starttls(context=ssl.create_default_context())
            if settings.username:
                smtp.login(settings.username, settings.password)
            attempting = True
            smtp.send_message(message)
            state = 'sent'
    except smtplib.SMTPAuthenticationError:
        log.warning('security_mail_authentication_failed')
    except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused, smtplib.SMTPDataError):
        state = 'pending' if item['attempts'] < 3 else 'failed'
        log.warning('security_mail_rejected')
    except (OSError, smtplib.SMTPException) as exc:
        state = 'uncertain' if attempting else ('pending' if item['attempts'] < 3 else 'failed')
        log.warning('security_mail_transport_failed category=%s',type(exc).__name__)
    except (ValueError, InvalidToken, ConfigurationError):
        log.warning('security_mail_configuration_or_envelope_invalid')
    finally:
        if smtp:
            with suppress(OSError):
                smtp.close()
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute(sql.SQL("""UPDATE {} SET state=%s,next_attempt=clock_timestamp()+interval '1 minute'*attempts,
                encrypted_token=CASE WHEN %s='pending' THEN encrypted_token ELSE NULL END WHERE id=%s AND state='sending'""").format(table('account_email_outbox')), (state,state,item['id']))
        # Neither recipient, token, body nor exception contents are logged.
        log.info('security_mail_delivery event=%s state=%s',item['event'],state)
    return True
