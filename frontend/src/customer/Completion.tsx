import { useEffect, useRef, useState } from 'react';
import { CheckCircle2 } from 'lucide-react';
import { Button } from '../components';
import { formatDate } from './api';
import { RatingForm } from './RatingForm';
import { RequestDialog } from './RequestDialog';
import type { DetailData } from './Detail';

export function Completion({data,reload}:{data:DetailData;reload:()=>Promise<void>}) {
  const [open,setOpen]=useState(false);
  const [busy,setBusy]=useState(false),[success,setSuccess]=useState('');
  const prompted=useRef(false);
  const eligible=data.status==='DA_DONG'&&data.can_rate&&!data.rating&&!['TU_CHOI_YEU_CAU','KHACH_HANG_HUY'].includes(data.termination_kind||'');
  useEffect(()=>{
    if(!eligible||prompted.current)return;
    // Wait until any existing dialog closes; do not stack an automatic reminder.
    const show=()=>{if(!prompted.current&&!document.querySelector('dialog[open]')){prompted.current=true;setOpen(true);}};
    const observer=new MutationObserver(show);observer.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['open']});
    show();return()=>observer.disconnect();
  },[eligible]);
  function dismiss(){if(!busy)setOpen(false);}
  return <>
    {success&&<p role="status" className="success-box customer-completion-success"><CheckCircle2 size={20} aria-hidden="true"/>{success}</p>}
    {data.status==='DA_GIAI_QUYET'&&<section className="panel"><h2>Yêu cầu đã được giải quyết</h2>
      <p>Phiếu từ quy trình cũ đang chờ Nhân viên hỗ trợ xác nhận hoàn tất. Bạn không cần xác nhận đóng phiếu; có thể đánh giá sau khi phiếu được đóng.</p>
      <Button className="secondary" onClick={()=>void reload()}>Làm mới trạng thái</Button>
    </section>}
    {eligible&&<section className="panel"><h2>Đánh giá hỗ trợ</h2><p>Phiếu đã hoàn tất. Bạn có thể đánh giá ngay hoặc để sau.</p>
      <Button onClick={()=>setOpen(true)}>Đánh giá trải nghiệm hỗ trợ</Button>
    </section>}
    {eligible&&open&&<RequestDialog title="Đánh giá trải nghiệm hỗ trợ" close={dismiss} busy={busy}>
      <p>Yêu cầu hỗ trợ của bạn đã được giải quyết và hoàn tất. Hãy chia sẻ mức độ hài lòng để giúp chúng tôi cải thiện chất lượng dịch vụ.</p>
      <h3>#HT-{data.id} · {data.title}</h3><p>Nhân viên phụ trách: <strong>{data.assigned_to||'Chưa có thông tin'}</strong></p>
      <RatingForm ticketId={data.id} busyChanged={setBusy} saved={async()=>{
        setOpen(false);setSuccess('Cảm ơn bạn đã đánh giá trải nghiệm hỗ trợ!');await reload();
      }}/>
      <div className="actions customer-profile-actions"><Button className="secondary" disabled={busy} onClick={dismiss}>Để sau</Button></div>
    </RequestDialog>}
    {data.status==='DA_DONG'&&data.rating&&data.termination_kind!=='TU_CHOI_YEU_CAU'&&<section className="panel"><h2>Đánh giá hỗ trợ</h2>
      <p>Đánh giá của bạn: <strong>{data.rating.stars}/5 sao</strong></p><p className="preserve-text">{data.rating.comment}</p><small>{formatDate(data.rating.created_at)} · Mỗi phiếu chỉ đánh giá một lần.</small>
    </section>}
  </>;
}
