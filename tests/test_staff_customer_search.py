"""Small isolated checks for the staff-only autocomplete endpoint."""
from contextlib import contextmanager
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from api.routes import staff, auth
from services import staff_service


class CustomerSearchTests(TestCase):
    def test_bounded_search_active_customers_and_escaped_keywords(self):
        cur=Mock();cur.fetchall.return_value=[dict(id='12',name='Khách thử',email='fixture@example.com')]
        @contextmanager
        def cursor(*args): yield cur
        with patch.object(staff_service,'staff_cursor',cursor),patch.object(staff_service,'execute') as execute:
            self.assertEqual(staff_service.customers('7','a'),[]);execute.assert_not_called()
            self.assertEqual(staff_service.customers('7',' Ab_% '),cur.fetchall.return_value)
            query,params=execute.call_args.args[1:]
            self.assertIn("n.vai_tro='KHACH_HANG'",query)
            self.assertIn("n.trang_thai='HOAT_DONG'",query)
            self.assertIn('n.email ILIKE %s',query);self.assertIn('LIMIT 8',query)
            self.assertEqual(params[:2],('%Ab\\_\\%%','%Ab\\_\\%%'))

    def test_authorized_and_forbidden_api_queries(self):
        app=FastAPI();app.include_router(staff.router)
        with TestClient(app) as client,patch.object(staff_service,'customers',return_value=[dict(id='12',name='Khách thử',email='fixture@example.com')]) as search:
            app.dependency_overrides[auth.authenticated_user]=lambda: SimpleNamespace(id='7',role='staff')
            response=client.get('/api/v1/staff/customers?search=fi')
            self.assertEqual(response.status_code,200);self.assertEqual(response.json()[0]['email'],'fixture@example.com')
            search.assert_called_once_with('7','fi');search.reset_mock()
            app.dependency_overrides[auth.authenticated_user]=lambda: SimpleNamespace(id='9',role='customer')
            self.assertEqual(client.get('/api/v1/staff/customers?search=fi').status_code,403)
            search.assert_not_called()
