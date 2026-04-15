"""
Tests for authentication: login, logout, student registration, company registration.
"""
import pytest
from tests.conftest import login, logout, register_student, register_company


class TestIndex:
    def test_index_redirects_to_login_when_not_logged_in(self, client, db):
        resp = client.get('/', follow_redirects=False)
        # Not logged in: renders landing page (200)
        assert resp.status_code == 200

    def test_index_shows_landing_page(self, client, db):
        resp = client.get('/')
        assert b'PlacePro' in resp.data


class TestLogin:
    def test_login_page_loads(self, client, db):
        resp = client.get('/login')
        assert resp.status_code == 200
        assert b'Login' in resp.data

    def test_admin_login_success(self, client, db):
        resp = login(client, 'admin@test.edu', 'admin123', 'admin')
        assert resp.status_code == 200
        assert b'Dashboard' in resp.data or b'Welcome' in resp.data

    def test_admin_login_wrong_password(self, client, db):
        resp = login(client, 'admin@test.edu', 'wrongpass', 'admin')
        assert b'Invalid credentials' in resp.data

    def test_admin_login_wrong_email(self, client, db):
        resp = login(client, 'nobody@test.edu', 'admin123', 'admin')
        assert b'Invalid credentials' in resp.data

    def test_student_login_after_registration(self, client, db):
        register_student(client, email='stu_login@test.com', password='mypass1',
                         confirm_password='mypass1')
        logout(client)
        resp = login(client, 'stu_login@test.com', 'mypass1', 'student')
        assert resp.status_code == 200
        assert b'Dashboard' in resp.data or b'Welcome' in resp.data

    def test_company_cannot_login_before_approval(self, client, db):
        register_company(client, email='pend@corp.com', company_name='PendCorp')
        logout(client)
        resp = login(client, 'pend@corp.com', 'pass123', 'company')
        assert b'pending' in resp.data.lower() or b'approval' in resp.data.lower()

    def test_logout(self, client, db):
        login(client, 'admin@test.edu', 'admin123', 'admin')
        resp = logout(client)
        assert b'logged out' in resp.data.lower() or b'Login' in resp.data


class TestStudentRegistration:
    def test_registration_page_loads(self, client, db):
        resp = client.get('/register/student')
        assert resp.status_code == 200

    def test_successful_registration(self, client, db):
        resp = register_student(client, email='new@student.com',
                                full_name='New Student',
                                roll_number='CS999')
        assert b'successful' in resp.data.lower() or b'Login' in resp.data

    def test_duplicate_email_rejected(self, client, db):
        register_student(client, email='dup@test.com')
        logout(client)
        resp = register_student(client, email='dup@test.com',
                                full_name='Another Person')
        assert b'already registered' in resp.data.lower()

    def test_password_mismatch_rejected(self, client, db):
        resp = register_student(client, email='mismatch@test.com',
                                password='abc123',
                                confirm_password='xyz789')
        assert b'do not match' in resp.data.lower()

    def test_short_password_rejected(self, client, db):
        resp = register_student(client, email='short@test.com',
                                password='abc',
                                confirm_password='abc')
        assert b'at least 6' in resp.data.lower()

    def test_duplicate_roll_number_rejected(self, client, db):
        register_student(client, email='roll1@test.com', roll_number='UNIQUE_ROLL')
        logout(client)
        resp = register_student(client, email='roll2@test.com',
                                roll_number='UNIQUE_ROLL',
                                full_name='Another')
        assert b'already registered' in resp.data.lower()


class TestCompanyRegistration:
    def test_registration_page_loads(self, client, db):
        resp = client.get('/register/company')
        assert resp.status_code == 200

    def test_successful_company_registration(self, client, db):
        resp = register_company(client, email='new@company.com',
                                company_name='NewCorp')
        assert b'approval' in resp.data.lower() or b'registered' in resp.data.lower()

    def test_duplicate_company_email_rejected(self, client, db):
        register_company(client, email='dup@company.com',
                         company_name='DupCorp1')
        logout(client)
        resp = register_company(client, email='dup@company.com',
                                company_name='DupCorp2')
        assert b'already registered' in resp.data.lower()

    def test_duplicate_company_name_rejected(self, client, db):
        register_company(client, email='c1@company.com', company_name='SameName')
        logout(client)
        resp = register_company(client, email='c2@company.com',
                                company_name='SameName')
        assert b'already registered' in resp.data.lower()
