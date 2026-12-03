import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { useLocation } from 'react-router-dom';
import { LockKeyhole, MessageCircle } from 'lucide-react';
import { api } from '../api';
import './unread.css';

type Summary = {available:boolean;total:number|null;items:{ticket_id:string;count:number}[];message?:string|null};
const Context=createContext<{data?:Summary;error:string;role?:'staff'|'manager'}>({error:''});
export function refreshUnread() {window.dispatchEvent(new Event('helpdesk-messages-changed'));}

export function UnreadMessagesProvider({role,children}:{role:'staff'|'manager';children:ReactNode}) {
  const [data,setData]=useState<Summary>();const [error,setError]=useState('');
  const {pathname}=useLocation();
  useEffect(()=>{
    let stopped=false;let running=false;let pending=false;let timer:ReturnType<typeof setTimeout>;
    const controller=new AbortController();
    async function load() {
      if(stopped||document.visibilityState!=='visible')return;
      if(running){pending=true;return;}
      running=true;clearTimeout(timer);
      try{const result=await api<Summary>(`/${role}/messages/internal-unread`,{signal:controller.signal});
        if(!stopped){setData(result);setError('');}
      }catch(e){if(!stopped){setData(undefined);setError((e as Error).message);}}
      finally{running=false;if(!stopped){timer=setTimeout(()=>void load(),pending?500:30000);pending=false;}}
    }
    const refresh=()=>void load();void load();
    window.addEventListener('helpdesk-messages-changed',refresh);
    document.addEventListener('visibilitychange',refresh);
    return()=>{stopped=true;controller.abort();clearTimeout(timer);window.removeEventListener('helpdesk-messages-changed',refresh);document.removeEventListener('visibilitychange',refresh);};
  },[role,pathname]);
  return <Context.Provider value={{data,error,role}}>{children}</Context.Provider>;
}

export function useInternalUnread(){return useContext(Context);}
export function UnreadBadge({count,label,internal=false}:{count?:number|null;label:string;internal?:boolean}) {
  if(!count)return null;
  return <span className="message-unread-badge" title={`${count} ${label}`} aria-label={`${count} ${label}`}>
    {internal?<LockKeyhole size={14} aria-hidden="true"/>:<MessageCircle size={14} aria-hidden="true"/>}
    <span>{count} <span className="message-unread-label">{label}</span></span>
  </span>;
}
export function InternalUnreadBadge({ticketId,compact=false}:{ticketId?:string;compact?:boolean}) {
  const {data,error,role}=useInternalUnread();
  if(error||data?.available===false)return <small className="message-unread-unavailable" title={error||data?.message||''}>{data?.available===false?'Tin nội bộ: cần migration 009':'Không tải được số tin nội bộ'}</small>;
  const count=ticketId?data?.items.find(item=>item.ticket_id===ticketId)?.count:data?.total;
  return <UnreadBadge count={count} internal label={compact?'tin nội bộ chưa đọc':`tin nội bộ chưa đọc từ ${role==='staff'?'Quản lý':'Nhân viên'}`}/>;
}
