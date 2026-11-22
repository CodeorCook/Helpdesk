import { useRef, useState, type FormEvent } from 'react';
import { Star } from 'lucide-react';
import { Button } from '../components';
import { customerApi } from './api';
import { reviewsChanged } from './reviewEvents';

const descriptions = ['Rất không hài lòng', 'Không hài lòng', 'Bình thường', 'Hài lòng', 'Rất hài lòng'];
export function ReviewStars({ stars }: { stars: number }) {
  return <span className="customer-review-stars" aria-label={`${stars}/5 sao`}>
    {[1,2,3,4,5].map(n => <Star key={n} size={17} aria-hidden="true" fill={n <= stars ? 'currentColor' : 'none'} className={n <= stars ? 'selected' : ''}/>)}<strong>{stars}/5</strong>
  </span>;
}
export function RatingForm({ ticketId, saved, cancel, busyChanged }: {
  ticketId: string; saved: () => void | Promise<void>; cancel?: () => void; busyChanged?: (busy: boolean) => void;
}) {
  const [stars,setStars] = useState(0), [hover,setHover] = useState(0), [comment,setComment] = useState('');
  const [busy,setBusy] = useState(false), [error,setError] = useState('');
  const [submitted,setSubmitted] = useState(false);
  const sending = useRef(false);
  async function submit(event: FormEvent) {
    event.preventDefault(); if (sending.current || submitted || !stars) return;
    sending.current = true; setBusy(true); busyChanged?.(true); setError('');
    try {
      await customerApi(`/tickets/${ticketId}/rating`, {method:'POST',body:JSON.stringify({stars,comment:comment.trim() || null})});
      setSubmitted(true);
      reviewsChanged();
      await saved();
    } catch(e) { setError((e as Error).message); return; }
    finally { sending.current=false; setBusy(false); busyChanged?.(false); }
  }
  return <form onSubmit={submit} className="customer-rating-form" aria-busy={busy}>
    <fieldset disabled={busy || submitted}><legend>Bạn hài lòng như thế nào về chất lượng hỗ trợ?</legend>
      <div className="customer-rating-picker" onMouseLeave={() => setHover(0)}>
        {[1,2,3,4,5].map(n => <label key={n} onMouseEnter={() => setHover(n)}>
          <input type="radio" name="review-stars" value={n} checked={stars===n} onChange={() => setStars(n)} required aria-label={`${n} sao: ${descriptions[n-1]}`}/>
          <Star size={34} aria-hidden="true" className={n <= (hover || stars) ? 'selected' : ''} fill={n <= (hover || stars) ? 'currentColor' : 'none'}/>
        </label>)}
      </div><p aria-live="polite">{descriptions[(hover || stars)-1] || 'Chọn từ 1 đến 5 sao'}</p>
      <label className="field">Nhận xét của bạn<textarea rows={4} maxLength={2000} value={comment} onChange={e => setComment(e.target.value)} placeholder="Chia sẻ trải nghiệm của bạn về quá trình hỗ trợ..."/></label>
    </fieldset>
    {error && <p className="error-box" role="alert">{error}</p>}
    <div className="actions customer-profile-actions">{cancel && <Button type="button" className="secondary" disabled={busy} onClick={cancel}>Hủy</Button>}
      <Button type="submit" disabled={busy || submitted || !stars}>{busy ? 'Đang gửi…' : submitted ? 'Đã gửi đánh giá' : 'Gửi đánh giá'}</Button></div>
  </form>;
}
