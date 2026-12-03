"""Focused isolated checks: no database, SMTP, or startup workers."""
from contextlib import contextmanager
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
import hashlib
import os
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from services import internal_read_service as service
from api.routes import staff, manager, auth
from api.routes.customer import mutation_guard
from services import conversation_service


class InternalReadTests(TestCase):
    def setUp(self):
        self.cur = Mock()
        @contextmanager
        def cursor(*args, **kwargs): yield self.cur
        self.scope = patch.object(service, 'cursor', cursor)
        self.scope.start(); self.addCleanup(self.scope.stop)

    def test_missing_schema_is_unknown_not_zero(self):
        with patch.object(service, 'available', return_value=False), patch.object(service, 'execute') as query:
            result = service.unread('manager', '12')
            self.assertFalse(result['available']); self.assertIsNone(result['total'])
            self.assertIn('009', result['message']); query.assert_not_called()

    def test_scoped_counts_and_no_message_contents(self):
        self.cur.fetchall.return_value=[{'ticket_id':'3','count':2},{'ticket_id':'5','count':1}]
        with patch.object(service, 'available', return_value=True), patch.object(service, 'execute') as query:
            for role in ('staff','manager'):
                result=service.unread(role, '12')
                self.assertEqual(result['total'], 3)
                statement, params=query.call_args.args[1:]
                self.assertIn('m.la_ghi_chu_noi_bo',statement)
                self.assertIn('m.nguoi_gui_ma<>%s',statement)
                self.assertIn('r.user_id=%s',statement)
                self.assertNotIn('noi_dung',statement)
                self.assertEqual(params[:3],['12', service.received(role),'12'])
                self.assertEqual('p.nhan_vien_phu_trach_ma=%s' in statement, role=='staff')

    def test_receipt_records_only_explicit_ids_for_this_account_and_channel(self):
        with patch.object(service,'available',return_value=True), patch.object(service,'execute') as query, \
                patch.object(service.manager,'ticket_row'):
            service.mark_read('manager','12',3,[7,8])
            statement, params=query.call_args.args[1:]
            self.assertEqual(params,('12',3,[7,8],'12','NHAN_VIEN'))
            self.assertIn('m.tn_ma=ANY(%s::bigint[])',statement)
            self.assertIn('m.phieu_ma=%s',statement)
            self.assertIn('m.la_ghi_chu_noi_bo',statement)
            self.assertIn('ON CONFLICT DO NOTHING',statement)
            self.assertNotIn('UPDATE',statement)
            # A second manager stores an independent receipt rather than clearing a global flag.
            service.mark_read('manager','13',3,[7])
            self.assertEqual(query.call_args.args[2][0],'13')

    def test_transferred_employee_cannot_acknowledge(self):
        with patch.object(service.staff,'row',return_value={'assigned_id':'99'}), patch.object(service,'execute') as query:
            with self.assertRaises(HTTPException) as caught: service.mark_read('staff','12',3,[7])
            self.assertEqual(caught.exception.status_code,409); query.assert_not_called()

    def test_missing_migration_cannot_write(self):
        with patch.object(service,'available',return_value=False), patch.object(service.manager,'ticket_row'), patch.object(service,'execute') as query:
            with self.assertRaises(HTTPException) as caught: service.mark_read('manager','12',3,[7])
            self.assertEqual(caught.exception.status_code,503); query.assert_not_called()

    def test_customer_feed_filters_internal_before_pagination(self):
        @contextmanager
        def scope(*args):
            yield self.cur,dict(status='DANG_XU_LY',status_label='Đang xử lý',assigned_to='Nhân viên')
        self.cur.fetchall.return_value=[];self.cur.fetchone.return_value={'id':'7'}
        with patch.object(conversation_service,'scope',scope), patch.object(service.staff,'execute') as query:
            result=conversation_service.conversation('customer','9',3)
            message_query=query.call_args_list[0].args[1]
            self.assertLess(message_query.index('NOT m.la_ghi_chu_noi_bo'),message_query.index('LIMIT 101'))
            self.assertFalse(result['can_view_internal']);self.assertFalse(result['can_send_internal'])
            self.assertNotIn('internal_unread',result)


class InternalReadAPITests(TestCase):
    def setUp(self):
        self.app=FastAPI(); self.app.include_router(staff.router); self.app.include_router(manager.router)
        self.client=TestClient(self.app); self.addCleanup(self.client.close)

    def test_no_customer_internal_endpoint(self):
        paths=self.app.openapi()['paths']
        self.assertFalse(any('/customer/' in path for path in paths))
        for role in ('staff','manager'):
            router=staff.router if role=='staff' else manager.router
            route=next(r for r in router.routes if getattr(r,'path','')==f'/api/v1/{role}/tickets/{{ticket_id}}/conversation/internal-read')
            self.assertIn(mutation_guard,[d.call for d in route.dependant.dependencies])

    def test_api_contract_and_role_guard(self):
        def denied(): raise HTTPException(403,'Forbidden')
        self.app.dependency_overrides[manager.manager]=denied
        with patch.object(service,'unread') as query:
            self.assertEqual(self.client.get('/api/v1/manager/messages/internal-unread').status_code,403)
            query.assert_not_called()
        self.app.dependency_overrides[manager.manager]=lambda: SimpleNamespace(id='12')
        with patch.object(service,'unread',return_value=dict(available=True,total=2,items=[dict(ticket_id='3',count=2)])):
            self.assertEqual(self.client.get('/api/v1/manager/messages/internal-unread').json()['total'],2)
        self.app.dependency_overrides[mutation_guard]=lambda: None
        with patch.object(service,'mark_read') as mark:
            response=self.client.post('/api/v1/manager/tickets/3/conversation/internal-read',json={'message_ids':[7]})
            self.assertEqual(response.status_code,204);mark.assert_called_once_with('manager','12',3,[7])
            self.assertEqual(self.client.post('/api/v1/manager/tickets/3/conversation/internal-read',json={'message_ids':[]}).status_code,422)

    def test_csrf_is_required_for_real_mutation_guard(self):
        self.app.dependency_overrides[manager.manager]=lambda: SimpleNamespace(id='12')
        self.app.dependency_overrides[auth.session_claims]=lambda: {'csrf':hashlib.sha256(b'fixture').hexdigest()}
        with patch.dict(os.environ,{'FRONTEND_ORIGINS':'http://localhost:5181'}), patch.object(service,'mark_read') as mark:
            path='/api/v1/manager/tickets/3/conversation/internal-read'
            self.assertEqual(self.client.post(path,json={'message_ids':[7]},headers={'Origin':'http://localhost:5181'}).status_code,403)
            mark.assert_not_called()
            self.assertEqual(self.client.post(path,json={'message_ids':[7]},headers={'Origin':'http://localhost:5181','X-CSRF-Token':'fixture'}).status_code,204)
