import { useId, useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { CheckCircle2, Eye, EyeOff, KeyRound, X } from 'lucide-react';
import { api } from './api';
import { useAuth } from './auth';
import { Button, Input } from './components';
import './passwords.css';

export function PasswordInput({label,name,autoComplete,newPassword=false}:{label:string;name:string;autoComplete:string;newPassword?:boolean}) {
  const id=useId();const [show,setShow]=useState(false);
  return <div className="password-field"><Input id={id} label={label} name={name} type={show?'text':'password'} required
    minLength={newPassword?12:1} maxLength={1024} autoComplete={autoComplete}/>
    <button className="password-toggle" type="button" aria-label={`${show?'Ẩn':'Hiện'} ${label.toLowerCase()}`} onClick={()=>setShow(!show)}>{show?<EyeOff size={19}/>:<Eye size={19}/>}</button></div>;
}

export function NewPasswordInputs() {return <>
  <PasswordInput label="Mật khẩu mới" name="password" autoComplete="new-password" newPassword/>
  <small>Từ 12 đến 1024 ký tự, có chữ và số hoặc ký tự đặc biệt. Có thể sử dụng một cụm từ dài.</small>
  <PasswordInput label="Xác nhận mật khẩu mới" name="password_confirmation" autoComplete="new-password"/>
</>;}

export function passwordValues(form:HTMLFormElement) {
  const fields=new FormData(form);
  const password=String(fields.get('password')??'');const password_confirmation=String(fields.get('password_confirmation')??'');
  if(password.length<12||password.length>1024||!/[\p{L}]/u.test(password)||!/[\P{L}]/u.test(password)) throw Error('Mật khẩu mới cần 12–1024 ký tự, có chữ và số hoặc ký tự đặc biệt.');
  if(password!==password_confirmation)throw Error('Xác nhận mật khẩu không khớp.');
  return {password,password_confirmation};
}

export function PasswordDialog({title,close,busy=false,children}:{title:string;close:()=>void;busy?:boolean;children:ReactNode}) {
  const ref=useRef<HTMLDialogElement>(null);const titleId=useId();
  useLayoutEffect(()=>{const dialog=ref.current!;const previous=document.activeElement;dialog.showModal();return()=>{dialog.close();if(previous instanceof HTMLElement&&previous.isConnected)previous.focus();};},[]);
  return <dialog ref={ref} className="auth-password-dialog" aria-labelledby={titleId} onCancel={e=>{e.preventDefault();if(!busy)close();}}>
    <header><h2 id={titleId}>{title}</h2><Button type="button" className="secondary" aria-label="Đóng" disabled={busy} onClick={close}><X size={18}/></Button></header>
    <div className="auth-password-body">{children}</div>
  </dialog>;
}

export function ChangePasswordDialog({close}:{close:()=>void}) {
  const gate=useRef(false);const [busy,setBusy]=useState(false);const [error,setError]=useState('');
  const {forgetSession}=useAuth();
  async function submit(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();if(gate.current)return;setError('');
    const form=e.currentTarget;
    try {
      const values=passwordValues(form);const current_password=String(new FormData(form).get('current_password')??'');
      if(current_password===values.password)throw Error('Mật khẩu mới phải khác mật khẩu hiện tại.');
      gate.current=true;setBusy(true);
      await api('/auth/change-password',{method:'POST',body:JSON.stringify({...values,current_password})});
      form.reset();forgetSession(true); // ProtectedRoute alone owns the re-login redirect.
    } catch(e) {setError((e as Error).message);} finally {gate.current=false;setBusy(false);}
  }
  return <PasswordDialog title="Đổi mật khẩu" busy={busy} close={close}>
    <p>Sau khi đổi mật khẩu, các phiên đăng nhập cũ sẽ hết hiệu lực. Bạn cần đăng nhập lại.</p>
    <form onSubmit={submit} aria-busy={busy}><fieldset disabled={busy}>
      <PasswordInput label="Mật khẩu hiện tại" name="current_password" autoComplete="current-password"/>
      <NewPasswordInputs/>
    </fieldset>{error&&<p role="alert" className="error-box">{error}</p>}
      <div className="actions"><Button type="button" className="secondary" disabled={busy} onClick={close}>Hủy</Button><Button disabled={busy}>{busy?'Đang đổi…':'Đổi mật khẩu'}</Button></div>
    </form>
  </PasswordDialog>;
}

export function PasswordButton({onClick,disabled=false}:{onClick:()=>void;disabled?:boolean}) {return <Button type="button" className="secondary" disabled={disabled} onClick={onClick}><KeyRound size={18}/>Đổi mật khẩu</Button>;}

export function AccountIdentity() {
  const {user}=useAuth();const [open,setOpen]=useState(false);const [changing,setChanging]=useState(false);
  return <><button type="button" className="identity customer-profile-trigger" aria-haspopup="dialog" aria-label="Thông tin tài khoản" onClick={()=>setOpen(true)}>
    <span className="avatar" aria-hidden="true">{user?.name.slice(0,1)}</span><span><strong>{user?.name}</strong><small>{user?.role_label}</small></span>
  </button>{open&&<PasswordDialog title="Thông tin tài khoản" busy={changing} close={()=>setOpen(false)}>
    <dl className="auth-account-info"><dt>Họ và tên</dt><dd>{user?.name}</dd><dt>Email</dt><dd>{user?.email}</dd><dt>Vai trò</dt><dd>{user?.role_label}</dd></dl>
    <div className="actions"><Button type="button" className="secondary" onClick={()=>setOpen(false)} disabled={changing}>Đóng</Button><PasswordButton onClick={()=>setChanging(true)}/></div>
    {changing&&<ChangePasswordDialog close={()=>setChanging(false)}/>} 
  </PasswordDialog>}</>;
}

export function PasswordSuccess({children}:{children:ReactNode}) {return <p className="success-box auth-password-success" role="status"><CheckCircle2 size={22} aria-hidden="true"/>{children}</p>;}
