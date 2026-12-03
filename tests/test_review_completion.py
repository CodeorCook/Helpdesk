"""Focused workflow checks with isolated cursors, never live database writes."""
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from psycopg.errors import UniqueViolation
from schemas.customer import RatingCreate
from schemas.staff import StatusChange
from services import customer_service as customer, staff_service as staff
from api.routes import customer as routes, auth


class StaffCompletionTests(TestCase):
    def setUp(self):
        self.cur=Mock();self.exits=[];self.version=datetime.now(timezone.utc)
        @contextmanager
        def transaction(*args,**kwargs):
            try:yield self.cur
            except BaseException:self.exits.append('rollback');raise
            else:self.exits.append('commit')
        self.scope=patch.object(staff,'staff_cursor',transaction);self.scope.start();self.addCleanup(self.scope.stop)
        self.ticket=dict(status='DANG_XU_LY',updated_at=self.version)
        self.body=StatusChange(status='DA_GIAI_QUYET',expected_updated_at=self.version,confirm_complete=True)

    def test_one_transaction_two_ordered_transitions_no_rating(self):
        with patch.object(staff,'processor',return_value=(self.ticket,{})),patch.object(staff,'change_status') as change,patch.object(staff,'row',return_value={'status':'DA_DONG'}):
            self.assertEqual(staff.update_status('7',1,self.body)['status'],'DA_DONG')
            self.assertEqual([c.args[3:] for c in change.call_args_list],[('DANG_XU_LY','DA_GIAI_QUYET'),('DA_GIAI_QUYET','DA_DONG')])
            self.assertEqual(self.exits,['commit'])

    def test_second_transition_failure_leaves_transaction_uncommitted(self):
        with patch.object(staff,'processor',return_value=(self.ticket,{})),patch.object(staff,'change_status',side_effect=[None,RuntimeError('isolated close failure')]):
            with self.assertRaises(RuntimeError):staff.update_status('7',1,self.body)
        self.assertEqual(self.exits,['rollback'])

    def test_stale_version_and_missing_confirmation(self):
        for body in (StatusChange(status='DA_GIAI_QUYET'),StatusChange(status='DA_GIAI_QUYET',confirm_complete=True,expected_updated_at=self.version-timedelta(seconds=1))):
            with patch.object(staff,'processor',return_value=(self.ticket,{})),patch.object(staff,'change_status') as change:
                with self.assertRaises(HTTPException) as exc:staff.update_status('7',1,body)
                self.assertEqual(exc.exception.status_code,409);change.assert_not_called()

    def test_legacy_resolution_is_not_recorded_again(self):
        with patch.object(staff,'processor',return_value=({**self.ticket,'status':'DA_GIAI_QUYET'},{})),patch.object(staff,'change_status') as change,patch.object(staff,'row',return_value={}):
            staff.update_status('7',1,self.body)
            change.assert_called_once_with(self.cur,'7',1,'DA_GIAI_QUYET','DA_DONG')

    def test_processor_rejects_wrong_assignee_and_closed_ticket(self):
        for status,assigned in [('DANG_XU_LY','8'),('DA_DONG','7')]:
            with patch.object(staff,'lock_operations'),patch.object(staff,'row',return_value={'assigned_id':assigned,'status':status,'group_id':'1'}),patch.object(staff,'active_assignment',return_value={'nhan_vien_ma':'7'}),patch.object(staff,'eligible',return_value=[{'id':'7'}]):
                with self.assertRaises(HTTPException):staff.processor(self.cur,'7',1,allow_resolved=True)


class IndependentRatingTests(TestCase):
    def setUp(self):
        self.cur=Mock()
        @contextmanager
        def transaction(*args):yield self.cur
        self.scope=patch.object(customer,'customer_cursor',transaction);self.scope.start();self.addCleanup(self.scope.stop)

    def test_complete_flag_cannot_close_and_customer_close_is_disabled(self):
        with patch.object(customer,'locked_ticket'),patch.object(customer,'execute') as query:
            with self.assertRaises(HTTPException) as exc:customer.rate_ticket('7',1,RatingCreate(stars=5,complete=True))
            self.assertEqual(exc.exception.status_code,409);query.assert_not_called()
        with patch.object(customer,'ticket_row'),patch.object(customer,'execute') as query:
            with self.assertRaises(HTTPException):customer.close_ticket('7',1,None)
            query.assert_not_called()

    def test_rating_only_inserts_and_duplicates_conflict(self):
        self.cur.fetchone.side_effect=[{'id':'1'},{'stars':1}]
        with patch.object(customer,'locked_ticket'),patch.object(customer,'execute') as query:
            self.assertEqual(customer.rate_ticket('7',1,RatingCreate(stars=1))['stars'],1)
            self.assertTrue(any('INSERT INTO {danh_gia}' in c.args[1] for c in query.call_args_list))
            self.assertFalse(any('UPDATE' in c.args[1] for c in query.call_args_list))
        with patch.object(customer,'locked_ticket'),patch.object(customer,'execute',side_effect=UniqueViolation()):
            with self.assertRaises(HTTPException) as exc:customer.rate_ticket('7',1,RatingCreate(stars=5))
            self.assertEqual(exc.exception.status_code,409)

    def test_api_validation_and_role_guard(self):
        app=FastAPI();app.include_router(routes.router)
        app.dependency_overrides[auth.authenticated_user]=lambda:SimpleNamespace(id='7',role='customer')
        app.dependency_overrides[routes.mutation_guard]=lambda:None
        with TestClient(app) as client,patch.object(customer,'rate_ticket') as rate:
            for stars in (0,6):self.assertEqual(client.post('/api/v1/customer/tickets/1/rating',json={'stars':stars}).status_code,422)
            rate.assert_not_called()
            app.dependency_overrides[auth.authenticated_user]=lambda:SimpleNamespace(id='8',role='staff')
            self.assertEqual(client.post('/api/v1/customer/tickets/1/rating',json={'stars':5}).status_code,403);rate.assert_not_called()
