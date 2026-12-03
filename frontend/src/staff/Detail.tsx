import { TicketSLA } from '../TicketSLA';
import {EscalationPanel,EscalationHistory,type Escalation} from './EscalationPanel';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Navigate, useLocation, useParams } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';
import { Conversation } from '../chat/Conversation';
import { Button } from '../components';
import { RequestDialog } from '../customer/RequestDialog';
import { formatDate } from '../customer/api';
import { staffApi, type StaffTicket } from './api';

type Detail = StaffTicket & {
  escalation_available?:boolean;
  escalations?:Escalation[];
  customer: { id: string; name: string };
  can_process: boolean;
  can_complete_legacy?:boolean;
  routing_warning: string | null;
  request_snapshot?: {
    title: string; description: string; type_name: string | null; sla_name: string | null;
    sla_state: string; response_due: string | null; resolution_due: string | null;
  } | null;
};

const transitions = {
  DANG_XU_LY: 'Tiếp tục xử lý',
  TAM_DUNG: 'Tạm dừng',
  DA_GIAI_QUYET: 'Đã giải quyết',
};
type Transition = keyof typeof transitions;

export function StaffDetail() {
  const { id } = useParams();
  return <TicketDetail key={id} id={id!}/>;
}

function TicketDetail({ id }: { id: string }) {
  const location = useLocation();
  const [data, setData] = useState<Detail>();
  const [error, setError] = useState('');
  const [ownEscalations,setOwnEscalations]=useState<Escalation[]>([]);
  const [notice, setNotice] = useState('');
  const [nextStatus, setNextStatus] = useState<Transition | ''>('');
  const [statusError, setStatusError] = useState('');
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);
  const loadVersion = useRef(0);

  const load = useCallback(async () => {
    const version = ++loadVersion.current;
    try {
      const result = await staffApi<Detail>(`/tickets/${id}`);
      if (version === loadVersion.current) { setData(result); setOwnEscalations([]); setError(''); }
    } catch (e) {
      if (version === loadVersion.current) { setData(undefined); setError((e as Error).message);
        try{const history=await staffApi<Escalation[]>(`/tickets/${id}/escalations`);if(version===loadVersion.current){setOwnEscalations(history);if(history.length)setError('');}}catch{/* No escalation access does not grant ticket access. */}
      }
    }
  }, [id]);
  useEffect(() => { void load(); return () => { loadVersion.current++; }; }, [load]);

  async function confirmStatus() {
    if (!nextStatus || !(data?.can_process || (data?.can_complete_legacy && nextStatus==='DA_GIAI_QUYET')) || inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setStatusError('');
    setNotice('');
    try {
      const updated = await staffApi<StaffTicket>(`/tickets/${id}/status`, {
        method: 'POST', body: JSON.stringify({ status: nextStatus, expected_updated_at:data.updated_at,
          ...(nextStatus==='DA_GIAI_QUYET'?{confirm_complete:true}:{}) }),
      });
      setData(current => current && ({
        ...current, ...updated, can_process: ['DANG_XU_LY','TAM_DUNG'].includes(updated.status) && current.can_process,
        can_complete_legacy:false,
      }));
      setNextStatus('');
      setNotice(nextStatus==='DA_GIAI_QUYET'?'Đã giải quyết và đóng phiếu hỗ trợ.':'Đã cập nhật trạng thái phiếu.');
      await load();
    } catch (e) {
      setStatusError((e as Error).message);
      await load();
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  if (data?.status === 'MOI') return <Navigate to={`/staff/requests/${id}`} replace/>;
  const allowed: Transition[] = data?.can_process && data.status === 'DANG_XU_LY' ? ['TAM_DUNG', 'DA_GIAI_QUYET']
    : data?.can_process && data.status === 'TAM_DUNG' ? ['DANG_XU_LY', 'DA_GIAI_QUYET']
    : data?.can_complete_legacy ? ['DA_GIAI_QUYET'] : [];
  const snapshot = data?.request_snapshot;

  return <>
    <nav className="staff-review-breadcrumb staff-detail-breadcrumb" aria-label="Đường dẫn điều hướng">
      <Link to="/staff/mine" className="text-link">Phiếu của tôi</Link>
      <ChevronRight size={16} aria-hidden="true"/>
      <span aria-current="page">Phiếu #HT-{id}</span>
    </nav>
    {error && <p role="alert" className="error-box">{error}</p>}
    {(notice || location.state?.approved) && <p role="status" className="success-box">{notice || 'Đã lập phiếu hỗ trợ thành công.'}</p>}
    {!data && ownEscalations.length>0 && <section className="panel"><h2>Kết quả điều phối #HT-{id}</h2><p>Bạn chỉ đang xem các yêu cầu điều phối do mình gửi, không có quyền thao tác phiếu sau khi chuyển nhóm.</p><EscalationHistory items={ownEscalations}/></section>}
    {!data && !error && !ownEscalations.length && <p role="status">Đang tải phiếu…</p>}
    {data && <>
      <div className="page-heading">
        <div><h1>{data.title}</h1><p>{data.customer.name} · Khách hàng #{data.customer.id}</p></div>
        <span className="badge">{data.status_label}</span>
      </div>
      {data.routing_warning && <p className="confirm-box">{data.routing_warning}</p>}
      <div className="detail-grid">
        <div>
          <section className="panel">
            <h2>Nội dung yêu cầu</h2>
            <p className="preserve-text">{data.description}</p>
            {snapshot && <details><summary>Nội dung gốc trước khi lập phiếu</summary>
              <h3 className="preserve-text">{snapshot.title}</h3>
              <p>{snapshot.type_name || 'Chưa phân loại'}</p>
              <p className="preserve-text">{snapshot.description}</p>
              <small>SLA trước xét duyệt: {snapshot.sla_name || 'Chưa cấu hình'} · {snapshot.sla_state}</small>
              <p>Hạn phản hồi trước xét duyệt: {snapshot.response_due ? formatDate(snapshot.response_due) : 'Chưa có'}</p>
              <p>Hạn xử lý trước xét duyệt: {snapshot.resolution_due ? formatDate(snapshot.resolution_due) : 'Chưa có'}</p>
            </details>}
          </section>
          <Conversation role="staff" ticketId={data.id} revision={`${data.status}:${data.assigned_id}`} reload={load}
            headerStatus={data.status_label} headerAction={allowed.length > 0 && <select className="staff-chat-status"
              aria-label="Cập nhật trạng thái" value="" disabled={busy || !!nextStatus}
              onChange={event => { setStatusError(''); setNextStatus(event.target.value as Transition); }}>
              <option value="" disabled>Cập nhật trạng thái</option>
              {allowed.map(status => <option key={status} value={status}>{data.can_complete_legacy&&status==='DA_GIAI_QUYET'?'Hoàn tất phiếu đã giải quyết':transitions[status]}</option>)}
            </select>}/>
        </div>
        <aside>
          <section className="panel"><h2>Thông tin phiếu</h2><dl className="detail-meta">
            {[['Nhóm', data.group_name || 'Chưa xác định'], ['Phụ trách', data.assigned_to || 'Chưa phân công'],
              ['Loại', data.type_name || 'Chưa phân loại'], ['Ưu tiên', data.priority],
              ['Tạo lúc', formatDate(data.created_at)]].map(([label, value]) =>
              <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
          </dl></section>
          <TicketSLA ticket={data}/>
          <EscalationPanel ticket={data} items={data.escalations??[]} configured={Boolean(data.escalation_available)} canProcess={data.can_process} reload={load}/>
        </aside>
      </div>
    </>}
    {nextStatus && <RequestDialog title={nextStatus==='DA_GIAI_QUYET'?'Xác nhận hoàn tất phiếu hỗ trợ':'Xác nhận cập nhật trạng thái'} busy={busy}
      close={() => { if (!inFlight.current) setNextStatus(''); }}>
      <p>Phiếu <strong>#HT-{id}</strong></p>
      {nextStatus==='DA_GIAI_QUYET'&&<><p>Bạn xác nhận yêu cầu này đã được giải quyết và hoàn tất? Sau khi xác nhận, phiếu hỗ trợ sẽ được đóng và Khách hàng có thể đánh giá chất lượng dịch vụ.</p>
        <p><strong>{data?.title}</strong></p><p>Khách hàng: {data?.customer.name}</p></>}
      <p><strong>{data?.status_label ?? 'Không xác định'}</strong> → <strong>{nextStatus==='DA_GIAI_QUYET'?'Đã đóng':transitions[nextStatus]}</strong></p>
      {statusError && <p role="alert" className="error-box">{statusError}</p>}
      <div className="actions">
        <Button className="secondary" disabled={busy} onClick={() => setNextStatus('')}>Hủy</Button>
        <Button disabled={busy || !allowed.includes(nextStatus)} onClick={() => void confirmStatus()}>
          {busy ? 'Đang cập nhật…' : nextStatus==='DA_GIAI_QUYET'?'Xác nhận giải quyết và đóng phiếu':'Xác nhận'}
        </Button>
      </div>
    </RequestDialog>}
  </>;
}
