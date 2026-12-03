import { formatDate } from './customer/api';
import './ticket-sla.css';

type SLATicket={sla_name?:string|null;sla_state?:string;response_due?:string|null;resolution_due?:string|null};
export function TicketSLA({ticket,title='Theo dõi SLA'}:{ticket:SLATicket;title?:string}) {
  const state=ticket.sla_state||(ticket.sla_name?'Chưa đủ dữ liệu':'Chưa có SLA');
  const tone=state==='Quá hạn'?'overdue':state==='Sắp quá hạn'?'soon':state==='Trong hạn'?'on-time':'neutral';
  return <section className="panel ticket-sla"><h2>{title}</h2>
    <span className={`ticket-sla-state ticket-sla-${tone}`}>{state}</span>
    <dl className="detail-meta">
      <div><dt>Chính sách</dt><dd><span className="ticket-sla-name" tabIndex={ticket.sla_name?0:undefined} title={ticket.sla_name||undefined}>{ticket.sla_name||'Chưa có SLA'}</span></dd></div>
      <div><dt>Hạn phản hồi</dt><dd>{ticket.response_due?formatDate(ticket.response_due):'Chưa có'}</dd></div>
      <div><dt>Hạn xử lý</dt><dd>{ticket.resolution_due?formatDate(ticket.resolution_due):'Chưa có'}</dd></div>
    </dl>
  </section>;
}
