import { useEffect, useRef, useState, type FormEvent } from 'react';
import { CheckCircle2, Star } from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import { Button } from '../components';
import { customerApi, formatDate } from './api';
import { RequestDialog } from './RequestDialog';
import { RatingForm, ReviewStars } from './RatingForm';

type Review = {id:string;title:string;type_name:string|null;employee:string|null;employee_source:'history'|'current';completed_at:string;stars:number|null;comment:string|null;rated_at:string|null};
type ReviewPage = {items:Review[];total:number;page:number;page_size:number;completed:number;pending:number;reviewed:number};
const pages = (data:ReviewPage) => Math.max(1,Math.ceil(data.total/data.page_size));
export function CustomerReviews() {
  const [params,setParams] = useSearchParams();
  const [data,setData] = useState<ReviewPage>(), [error,setError] = useState(''), [notice,setNotice] = useState('');
  const [selected,setSelected] = useState<Review>(), [busy,setBusy] = useState(false), [revision,setRevision] = useState(0);
  const trigger=useRef<HTMLElement|null>(null);
  useEffect(() => {
    const changed=()=>setRevision(n=>n+1);
    window.addEventListener('customer-reviews-changed',changed);
    return ()=>window.removeEventListener('customer-reviews-changed',changed);
  },[]);
  useEffect(() => {
    let active=true; setError('');setData(undefined);
    const query=new URLSearchParams();
    for (const key of ['search','review_status','stars','page']) if(params.get(key)) query.set(key,params.get(key)!);
    query.set('page_size','5');
    customerApi<ReviewPage>(`/reviews?${query}`).then(result=>{
      if(!active)return;
      if(result.page>pages(result)){const next=new URLSearchParams(params);next.set('page',String(pages(result)));setParams(next,{replace:true});return;}
      setData(result);
    }).catch(e=>{if(active)setError(e.message);});
    return ()=>{active=false;};
  },[params,setParams,revision]);
  function filter(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();const next=new URLSearchParams();
    new FormData(event.currentTarget).forEach((value,key)=>{if(value)next.set(key,String(value));});next.set('page','1');setParams(next);
  }
  function move(page:number){const next=new URLSearchParams(params);next.set('page',String(page));setParams(next);}
  function open(item:Review,element:HTMLElement){trigger.current=element;setSelected(item);setNotice('');}
  function close(){if(busy)return;setSelected(undefined);requestAnimationFrame(()=>trigger.current?.isConnected?trigger.current.focus():document.getElementById('customer-reviews-heading')?.focus());}
  return <div className="customer-reviews-page">
    <div className="page-heading"><div><h1 id="customer-reviews-heading" tabIndex={-1}>Đánh giá hỗ trợ</h1><p>Chia sẻ trải nghiệm của bạn về chất lượng dịch vụ và xem lại những đánh giá đã gửi.</p></div></div>
    {notice && <p role="status" className="success-box customer-review-notice"><CheckCircle2 size={20}/>{notice}</p>}
    <div className="customer-review-stats">{[['Phiếu đã hoàn tất',data?.completed],['Chưa đánh giá',data?.pending],['Đã đánh giá',data?.reviewed]].map(([label,count],i)=><section className={`panel customer-review-stat stat-${i}`} key={label}><span>{label}</span><strong>{count ?? '—'}</strong></section>)}</div>
    <form className="panel customer-review-filters" key={params.toString()} onSubmit={filter}>
      <label className="field">Tiêu đề phiếu<input name="search" maxLength={200} defaultValue={params.get('search')||''} placeholder="Nhập tiêu đề phiếu cần tìm..."/></label>
      <label className="field">Trạng thái đánh giá<select name="review_status" defaultValue={params.get('review_status')||''}><option value="">Tất cả</option><option value="pending">Chưa đánh giá</option><option value="reviewed">Đã đánh giá</option></select></label>
      <label className="field">Số sao<select name="stars" defaultValue={params.get('stars')||''}><option value="">Tất cả</option>{[1,2,3,4,5].map(n=><option key={n} value={n}>{n} sao</option>)}</select></label>
      <div className="actions"><Button type="submit">Lọc dữ liệu</Button><Button type="button" className="secondary" onClick={()=>setParams({page:'1'})}>Xóa lọc</Button></div>
    </form>
    {error && <p role="alert" className="error-box">{error} <Button className="secondary" onClick={()=>setRevision(n=>n+1)}>Thử lại</Button></p>}
    {!data && !error && <p role="status">Đang tải đánh giá…</p>}
    {data && <section className="panel customer-review-panel">
      {!data.items.length ? <div className="empty-state"><h2>{data.completed===0?'Bạn chưa có phiếu hỗ trợ nào hoàn tất để đánh giá.':'Không có phiếu phù hợp với bộ lọc.'}</h2></div> :
      <div className="table-scroll"><table className="customer-review-table"><colgroup>{[10,23,16,17,22,12].map((width,i)=><col key={i} style={{width:`${width}%`}}/>)}</colgroup><thead><tr>{['Mã phiếu','Tiêu đề phiếu','Nhân viên hỗ trợ','Số sao đánh giá','Nội dung đánh giá','Ngày đánh giá'].map(t=><th key={t}>{t}</th>)}</tr></thead>
        <tbody>{data.items.map(item=><tr key={item.id} className={item.stars===null?'unreviewed':''} tabIndex={0}
          aria-label={`#HT-${item.id}: ${item.stars===null?'Đánh giá ngay':'Xem đánh giá'}`} onClick={e=>open(item,e.currentTarget)}
          onKeyDown={e=>{if(e.target===e.currentTarget && ['Enter',' '].includes(e.key)){e.preventDefault();open(item,e.currentTarget);}}}>
          <td data-label="Mã phiếu"><strong className="text-link">#HT-{item.id}</strong></td>
          <td data-label="Tiêu đề phiếu" title={item.title}><span className="customer-review-excerpt">{item.title}</span></td>
          <td data-label="Nhân viên hỗ trợ">{item.employee||'Chưa có thông tin'}{item.employee && item.employee_source==='current' && <small>Thông tin phụ trách hiện có</small>}</td>
          <td data-label="Số sao">{item.stars===null?<span className="customer-review-invite"><Star size={17} aria-hidden="true"/>Đánh giá ngay</span>:<ReviewStars stars={item.stars}/>}</td>
          <td data-label="Nhận xét"><span className="customer-review-excerpt">{item.stars===null?'—':item.comment||'Không có nhận xét'}</span></td>
          <td data-label="Ngày đánh giá">{item.rated_at?formatDate(item.rated_at):'—'}</td>
        </tr>)}</tbody></table></div>}
      <nav className="customer-history-pagination" aria-label="Phân trang đánh giá"><Button className="secondary" disabled={data.page<=1} onClick={()=>move(data.page-1)}>Trước</Button>
        <span aria-live="polite"><span>Trang <strong>{data.page}</strong> / {pages(data)}</span><small>Hiển thị {data.total?`${(data.page-1)*data.page_size+1}–${Math.min(data.page*data.page_size,data.total)}`:'0'} trên tổng {data.total} phiếu</small></span>
        <Button className="secondary" disabled={data.page>=pages(data)} onClick={()=>move(data.page+1)}>Sau</Button></nav>
    </section>}
    {selected && <RequestDialog title={selected.stars===null?'Đánh giá hỗ trợ':'Chi tiết đánh giá'} close={close} busy={busy}>
      <h3>{selected.title} – #HT-{selected.id}</h3><dl className="detail-meta"><div><dt>Loại hỗ trợ</dt><dd>{selected.type_name||'Chưa phân loại'}</dd></div><div><dt>Nhân viên hỗ trợ</dt><dd>{selected.employee||'Chưa có thông tin'}{selected.employee && selected.employee_source==='current'?' (thông tin hiện có)':''}</dd></div><div><dt>Thời gian hoàn tất</dt><dd>{formatDate(selected.completed_at)}</dd></div></dl>
      {selected.stars===null ? <RatingForm ticketId={selected.id} busyChanged={setBusy} cancel={close} saved={()=>{
        setSelected(undefined);setNotice('Cảm ơn bạn đã đánh giá chất lượng dịch vụ hỗ trợ!');requestAnimationFrame(()=>document.getElementById('customer-reviews-heading')?.focus());
      }}/> : <><ReviewStars stars={selected.stars}/><p className="preserve-text">{selected.comment||'Không có nhận xét'}</p><p>Đánh giá lúc: {selected.rated_at?formatDate(selected.rated_at):'—'}</p><Link className="text-link" to={`/customer/tickets/${selected.id}`}>Xem chi tiết yêu cầu</Link><div className="actions customer-profile-actions"><Button className="secondary" onClick={close}>Đóng</Button></div></>}
    </RequestDialog>}
  </div>;
}
