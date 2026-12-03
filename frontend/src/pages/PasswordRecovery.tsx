import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Button, Header, Input, PageContainer } from '../components';
import { api } from '../api';
import { useAuth } from '../auth';
import { authLink, safeReturnTo } from '../authNavigation';
import { NewPasswordInputs, passwordValues, PasswordSuccess, PasswordDialog } from '../passwords';

export function ForgotPassword() {
  const location=useLocation();const returnTo=safeReturnTo(new URLSearchParams(location.search).get('returnTo'));
  return <Navigate to={authLink('/login',returnTo)} replace state={{openForgotPassword:true}}/>;
}

export function ForgotPasswordDialog({email='',close}:{email?:string;close:()=>void}) {
  const gate=useRef(false);const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [success,setSuccess]=useState('');
  async function submit(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();if(gate.current)return;gate.current=true;setBusy(true);setError('');setSuccess('');
    try {const result=await api<{message:string}>('/auth/forgot-password',{method:'POST',body:JSON.stringify({email:String(new FormData(e.currentTarget).get('email')).trim()})});setSuccess(result.message);}
    catch(e){setError((e as Error).message);}finally{gate.current=false;setBusy(false);}
  }
  return <PasswordDialog title="Quên mật khẩu" busy={busy} close={close}>
    <p>Nhập email đã đăng ký tài khoản. Nếu thông tin hợp lệ, hệ thống sẽ gửi hướng dẫn đặt lại mật khẩu đến email của bạn.</p>
    <form onSubmit={submit} aria-busy={busy}><Input id="recovery-email" name="email" label="Email" type="email" autoComplete="email" defaultValue={email} maxLength={150} required disabled={busy}/>
      {error&&<p className="error-box" role="alert">{error}</p>}{success&&<PasswordSuccess>{success} Vui lòng kiểm tra hộp thư và thư rác.</PasswordSuccess>}
      <div className="actions"><Button type="button" className="secondary" disabled={busy} onClick={close}>Hủy</Button>
        <Button disabled={busy}>{busy?'Đang gửi…':'Gửi liên kết khôi phục'}</Button></div>
    </form>
  </PasswordDialog>;
}

export function ResetPassword() {
  const {forgetSession}=useAuth();
  const location=useLocation();const navigate=useNavigate();const gate=useRef(false);
  const [token,setToken]=useState(()=>new URLSearchParams(location.hash.slice(1)).get('token')??'');
  const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [success,setSuccess]=useState('');
  useEffect(()=>{
    if(!location.hash)return;
    setToken(new URLSearchParams(location.hash.slice(1)).get('token')??'');
    // Fragment never reaches the server/referrer; replace removes it from this history entry.
    navigate('/reset-password',{replace:true,state:null});
  },[location.hash,navigate]);
  async function submit(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();if(gate.current)return;setError('');const form=e.currentTarget;
    try {const values=passwordValues(form);gate.current=true;setBusy(true);
      const result=await api<{message:string}>('/auth/reset-password',{method:'POST',body:JSON.stringify({...values,token})});
      form.reset();setToken('');forgetSession();setSuccess(result.message);
    }catch(e){setError((e as Error).message);}finally{gate.current=false;setBusy(false);}
  }
  const valid=/^[A-Za-z0-9_-]{43}$/.test(token);
  return <><Header simple/><main id="main-content"><PageContainer className="auth-password-page"><section className="panel"><h1>Đặt lại mật khẩu</h1>
    {success?<PasswordSuccess>{success}</PasswordSuccess>:valid?<form onSubmit={submit} aria-busy={busy}>
      <fieldset disabled={busy}><NewPasswordInputs/></fieldset>{error&&<p className="error-box" role="alert">{error}</p>}
      <Button disabled={busy}>{busy?'Đang đặt lại…':'Đặt lại mật khẩu'}</Button>
    </form>:<p className="error-box" role="alert">Liên kết không hợp lệ. Vui lòng mở lại liên kết trong email hoặc yêu cầu liên kết mới.</p>}
    {!success&&<Link className="text-link" to="/forgot-password">Yêu cầu liên kết mới</Link>}
    <Link className="text-link" to="/login">Quay lại đăng nhập</Link>
  </section></PageContainer></main></>;
}
