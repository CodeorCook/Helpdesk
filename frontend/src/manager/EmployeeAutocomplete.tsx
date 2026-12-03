import { useEffect, useId, useRef, useState } from 'react';
import { managerApi, type Account, type Page } from './api';

// Same debounce/abort/version and keyboard pattern as CustomerAutocomplete.
// Keep customer selection unchanged; employee eligibility also depends on memberships.
export function EmployeeAutocomplete({selected,onSelect,existing,disabled=false}:{selected?:Account;onSelect:(person:Account|undefined)=>void;existing:string[];disabled?:boolean}) {
  const id=useId();const input=useRef<HTMLInputElement>(null);
  const [search,setSearch]=useState('');const [items,setItems]=useState<Account[]>([]);
  const [open,setOpen]=useState(false);const [active,setActive]=useState(-1);
  const [loading,setLoading]=useState(false);const [searched,setSearched]=useState(false);const [error,setError]=useState('');
  const version=useRef(0);
  const eligible=(person:Account)=>person.role==='NHAN_VIEN'&&person.status==='HOAT_DONG'&&Array.isArray(person.memberships)&&!person.memberships.length&&!existing.includes(person.id);
  useEffect(()=>{
    if(selected||disabled||search.trim().length<2)return;
    const controller=new AbortController();const current=++version.current;
    setLoading(true);setSearched(false);setError('');
    const timer=setTimeout(()=>{
      void managerApi<Page<Account>>('/users?role=NHAN_VIEN&status=HOAT_DONG&page=1&page_size=8&search='+encodeURIComponent(search.trim()),{signal:controller.signal})
        .then(result=>{if(!controller.signal.aborted&&version.current===current){setItems(result.items);setActive(-1);setSearched(true);}})
        .catch(e=>{if(!controller.signal.aborted&&version.current===current){setItems([]);setError((e as Error).message);}})
        .finally(()=>{if(!controller.signal.aborted&&version.current===current)setLoading(false);});
    },300);
    return()=>{clearTimeout(timer);controller.abort();};
  },[search,selected,disabled]);
  function edit(value:string){version.current++;onSelect(undefined);setSearch(value);setItems([]);setActive(-1);setOpen(true);setLoading(false);setSearched(false);setError('');}
  function choose(person:Account){if(disabled||!eligible(person))return;version.current++;onSelect(person);setSearch(person.name);setOpen(false);setItems([]);setActive(-1);setLoading(false);setError('');}
  const expanded=open&&!selected&&search.trim().length>=2;
  useEffect(()=>{if(expanded&&active>=0)document.getElementById(id+'-option-'+active)?.scrollIntoView({block:'nearest'});},[expanded,active,id]);
  return <div className="manager-employee-combobox" onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget as Node|null))setOpen(false);}}>
    <label className="field" htmlFor={id}><span>Tìm và chọn nhân viên</span></label>
    <input ref={input} id={id} role="combobox" aria-autocomplete="list" aria-expanded={expanded} aria-controls={expanded?id+'-list':undefined}
      aria-activedescendant={expanded&&active>=0?id+'-option-'+active:undefined} aria-describedby={id+'-help'}
      placeholder="Nhập tên, email hoặc mã nhân viên..." autoComplete="off" maxLength={150} required disabled={disabled}
      value={search} onChange={e=>edit(e.target.value)} onFocus={()=>setOpen(true)} onKeyDown={e=>{
        if(e.key==='Escape'&&expanded){setOpen(false);setActive(-1);e.preventDefault();e.stopPropagation();return;}
        if((e.key==='ArrowDown'||e.key==='ArrowUp')&&!selected){
          e.preventDefault();setOpen(true);
          for(let step=1;step<=items.length;step++){
            const index=(active+(e.key==='ArrowDown'?step:-step)+items.length*2+(active<0&&e.key==='ArrowUp'?1:0))%items.length;
            if(eligible(items[index])){setActive(index);break;}
          }
        }
        if(e.key==='Enter'&&!selected){e.preventDefault();if(expanded&&active>=0&&items[active])choose(items[active]);}
      }}/>
    {expanded&&<div className="manager-employee-suggestions">
      <ul id={id+'-list'} role="listbox" aria-label="Nhân viên phù hợp">
        {items.map((person,index)=><li key={person.id} id={id+'-option-'+index} role="option" aria-selected={index===active} aria-disabled={!eligible(person)}
          onMouseDown={e=>e.preventDefault()} onClick={()=>choose(person)} onMouseEnter={()=>{if(eligible(person))setActive(index);}}>
          <strong>{person.name}</strong><span>{person.email} · #{person.id}</span>
          {!eligible(person)&&<small>{existing.includes(person.id)?'Đã là thành viên nhóm này':person.memberships?.length?`Đang thuộc nhóm ${person.memberships.map(group=>group.name).join(', ')}. Sử dụng Chuyển nhóm để điều chỉnh.`:'Không đủ điều kiện thêm vào nhóm'}</small>}
        </li>)}
      </ul>
      {loading&&<p role="status">Đang tìm nhân viên…</p>}
      {!loading&&searched&&!items.length&&!error&&<p role="status">Không tìm thấy Nhân viên hỗ trợ đang hoạt động phù hợp.</p>}
      {error&&<p className="field-error" role="alert">{error}</p>}
    </div>}
    <small id={id+'-help'} aria-live="polite">{selected?<>Đã chọn: <strong>{selected.name}</strong> · {selected.email} · #{selected.id}</>:'Nhập ít nhất 2 ký tự. Chỉ có thể thêm nhân viên chưa thuộc nhóm nào.'}</small>
    {selected&&<button type="button" className="text-link manager-employee-change" disabled={disabled} onClick={()=>{edit('');input.current?.focus();}}>Thay đổi nhân viên</button>}
  </div>;
}
