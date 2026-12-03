import { useEffect, useId, useRef, useState } from 'react';
import { staffApi } from './api';

export type CustomerOption={id:string;name:string;email:string};
export function CustomerAutocomplete({selected,onSelect,disabled=false}:{selected?:CustomerOption;onSelect:(person:CustomerOption|undefined)=>void;disabled?:boolean}) {
  const id=useId();const input=useRef<HTMLInputElement>(null);
  const [search,setSearch]=useState('');const [items,setItems]=useState<CustomerOption[]>([]);
  const [open,setOpen]=useState(false);const [active,setActive]=useState(-1);
  const [loading,setLoading]=useState(false);const [searched,setSearched]=useState(false);const [error,setError]=useState('');
  const version=useRef(0);
  useEffect(()=>{
    if(selected||disabled||search.trim().length<2)return;
    const controller=new AbortController();const current=++version.current;
    setLoading(true);setSearched(false);setError('');
    const timer=setTimeout(()=>{
      void staffApi<CustomerOption[]>('/customers?search='+encodeURIComponent(search.trim()),{signal:controller.signal})
        .then(result=>{if(!controller.signal.aborted&&version.current===current){setItems(result);setActive(-1);setSearched(true);}})
        .catch(e=>{if(!controller.signal.aborted&&version.current===current){setItems([]);setError((e as Error).message);}})
        .finally(()=>{if(!controller.signal.aborted&&version.current===current)setLoading(false);});
    },300);
    return()=>{clearTimeout(timer);controller.abort();};
  },[search,selected,disabled]);
  function edit(value:string){version.current++;onSelect(undefined);setSearch(value);setItems([]);setActive(-1);setOpen(true);setLoading(false);setSearched(false);setError('');}
  function choose(person:CustomerOption){version.current++;onSelect(person);setSearch(person.name);setOpen(false);setItems([]);setActive(-1);setLoading(false);setError('');}
  const expanded=open&&!selected&&search.trim().length>=2;
  useEffect(()=>{if(expanded&&active>=0)document.getElementById(id+'-option-'+active)?.scrollIntoView({block:'nearest'});},[expanded,active,id]);
  return <div className="staff-customer-combobox staff-new-wide" onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget as Node|null))setOpen(false);}}>
    <label className="field" htmlFor={id}><span>Khách hàng</span></label>
    <input ref={input} id={id} role="combobox" aria-autocomplete="list" aria-expanded={expanded} aria-controls={id+'-list'}
      aria-activedescendant={expanded&&active>=0?id+'-option-'+active:undefined} aria-describedby={id+'-help'}
      placeholder="Nhập tên, email hoặc mã khách hàng..." autoComplete="off" maxLength={150} required disabled={disabled}
      value={search} onChange={e=>edit(e.target.value)} onFocus={()=>setOpen(true)} onKeyDown={e=>{
        if(e.key==='Escape'){setOpen(false);setActive(-1);e.preventDefault();return;}
        if((e.key==='ArrowDown'||e.key==='ArrowUp')&&!selected){
          e.preventDefault();setOpen(true);if(items.length)setActive(index=>e.key==='ArrowDown'?(index+1)%items.length:(index<=0?items.length-1:index-1));
        }
        if(e.key==='Enter'&&!selected){e.preventDefault();if(expanded&&active>=0&&items[active])choose(items[active]);}
      }}/>
    {expanded&&<div className="staff-customer-suggestions">
      <ul id={id+'-list'} role="listbox" aria-label="Khách hàng phù hợp">
        {items.map((person,index)=><li key={person.id} id={id+'-option-'+index} role="option" aria-selected={index===active}
          onMouseDown={e=>e.preventDefault()} onClick={()=>choose(person)} onMouseEnter={()=>setActive(index)}>
          <strong>{person.name}</strong><span>{person.email} · #{person.id}</span>
        </li>)}
      </ul>
      {loading&&<p role="status">Đang tìm khách hàng…</p>}
      {!loading&&searched&&!items.length&&!error&&<p role="status">Không tìm thấy Khách hàng đang hoạt động phù hợp.</p>}
      {error&&<p className="field-error" role="alert">{error}</p>}
    </div>}
    <small id={id+'-help'} aria-live="polite">{selected?<>Đã chọn: <strong>{selected.name}</strong> · {selected.email} · #{selected.id}</>:'Nhập ít nhất 2 ký tự và chọn một khách hàng trong gợi ý.'}</small>
    {selected&&<button type="button" className="text-link staff-customer-change" disabled={disabled} onClick={()=>{edit('');input.current?.focus();}}>Thay đổi khách hàng</button>}
  </div>;
}
