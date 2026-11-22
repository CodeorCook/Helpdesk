import { useState } from 'react';
import { Button } from '../components';
import { customerApi, formatDate } from './api';
import { RatingForm } from './RatingForm';
import { reviewsChanged } from './reviewEvents';
import type { DetailData } from './Detail';
export function Completion({data,reload}:{data:DetailData;reload:()=>Promise<void>}){
 const [confirm,setConfirm]=useState(false);const [error,setError]=useState('');const [busy,setBusy]=useState(false);const [success,setSuccess]=useState('');
 async function close(){setBusy(true);setError('');try{await customerApi(`/tickets/${data.id}/close`,{method:'POST',body:'{}'});setConfirm(false);setSuccess('Đã xác nhận đóng phiếu.');reviewsChanged();await reload();}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 return <>{error&&<p role="alert" className="error-box">{error}</p>}{success&&<p role="status" className="success-box">{success}</p>}{data.status==='DA_GIAI_QUYET'&&<section className="panel"><h2>Yêu cầu đã được giải quyết</h2><p>Xác nhận đóng khi vấn đề của bạn đã được hỗ trợ xong.</p><Button onClick={()=>setConfirm(true)} disabled={busy}>Đóng phiếu</Button>{confirm&&<div className="confirm-box" role="group" aria-label="Xác nhận đóng phiếu"><p>Sau khi đóng, bạn không thể gửi thêm trao đổi hoặc tệp. Bạn muốn xác nhận đóng phiếu này?</p><div className="actions"><Button onClick={()=>void close()} disabled={busy}>Xác nhận đóng</Button><Button className="secondary" disabled={busy} onClick={()=>setConfirm(false)}>Quay lại</Button></div></div>}</section>}{data.status==='DA_DONG'&&(data.can_rate||data.rating)&&<section className="panel"><h2>Đánh giá hỗ trợ</h2>{data.rating?<><p>Đánh giá của bạn: <strong>{data.rating.stars}/5 sao</strong></p><p className="preserve-text">{data.rating.comment}</p><small>{formatDate(data.rating.created_at)} · Mỗi phiếu chỉ đánh giá một lần.</small></>:<RatingForm ticketId={data.id} saved={async()=>{setSuccess("Cảm ơn bạn đã đánh giá chất lượng dịch vụ hỗ trợ!");await reload();}}/>}</section>}</>;
}
