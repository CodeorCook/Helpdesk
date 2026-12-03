import { EmployeeAutocomplete } from './EmployeeAutocomplete';
import { useRef, useState, type FormEvent } from 'react';
import { Button } from '../components';
import { ManagerDialog } from './Dialog';
import { managerApi, type Account } from './api';

export function MemberDialog({ groupId, existing, close, added }: {
  groupId: string;
  existing: string[];
  close: () => void;
  added: () => Promise<void>;
}) {
  const [selection, setSelection] = useState<Account>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const gate = useRef(false);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (gate.current || !selection || selection.role!=='NHAN_VIEN' || selection.status!=='HOAT_DONG' || !Array.isArray(selection.memberships) || selection.memberships.length || existing.includes(selection.id)) return;
    gate.current = true;
    setBusy(true);
    setError('');
    try {
      await managerApi(`/groups/${groupId}/members`, { method: 'POST', body: JSON.stringify({ employee_id: selection.id }) });
      await added();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      gate.current = false;
      setBusy(false);
    }
  }

  return <ManagerDialog title="Thêm thành viên" onClose={close} busy={busy}>
    {error && <p role="alert" className="error-box">{error}</p>}
    <form className="manager-form" onSubmit={add}>
      <EmployeeAutocomplete selected={selection} onSelect={setSelection} existing={existing} disabled={busy}/>
      <div className="actions manager-dialog-actions">
        <Button type="button" className="secondary" onClick={close} disabled={busy}>Hủy</Button>
        <Button disabled={busy || !selection || existing.includes(selection.id) || !!selection.memberships?.length}>{busy ? 'Đang xử lý…' : 'Thêm vào nhóm'}</Button>
      </div>
    </form>
  </ManagerDialog>;
}
