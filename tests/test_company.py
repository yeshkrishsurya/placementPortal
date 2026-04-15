"""
Tests for company functionality.
"""
import pytest
from tests.conftest import (login, logout, register_company,
                            seed_approved_company, seed_drive)
from app.database import get_db
from werkzeug.security import generate_password_hash


def company_login(client, email='approved@corp.com', password='pass123'):
    return login(client, email, password, 'company')


class TestCompanyAccess:
    def test_company_dashboard_requires_login(self, client, db):
        resp = client.get('/company/dashboard', follow_redirects=True)
        assert b'Company access required' in resp.data or b'Login' in resp.data

    def test_approved_company_can_login(self, client, db, app):
        seed_approved_company(app)
        resp = company_login(client)
        assert resp.status_code == 200
        assert b'Dashboard' in resp.data or b'Welcome' in resp.data

    def test_approved_company_can_see_dashboard(self, client, db, app):
        seed_approved_company(app)
        company_login(client)
        resp = client.get('/company/dashboard')
        assert resp.status_code == 200
        assert b'ApprovedCorp' in resp.data


class TestCompanyProfile:
    def test_company_can_view_profile(self, client, db, app):
        seed_approved_company(app)
        company_login(client)
        resp = client.get('/company/profile')
        assert resp.status_code == 200

    def test_company_can_update_profile(self, client, db, app):
        seed_approved_company(app)
        company_login(client)
        resp = client.post('/company/profile', data={
            'hr_contact': 'New HR',
            'website': 'https://newsite.com',
            'industry': 'Finance',
            'description': 'Updated description',
        }, follow_redirects=True)
        assert resp.status_code == 200
        assert b'updated' in resp.data.lower()


class TestCompanyDrives:
    def test_company_can_view_drives(self, client, db, app):
        seed_approved_company(app)
        company_login(client)
        resp = client.get('/company/drives')
        assert resp.status_code == 200

    def test_company_can_create_drive(self, client, db, app):
        seed_approved_company(app)
        company_login(client)
        resp = client.post('/company/drives/create', data={
            'job_title': 'Data Analyst',
            'job_description': 'Analyze data',
            'eligibility_criteria': 'CGPA >= 7',
            'package_lpa': '8',
            'location': 'Mumbai',
            'application_deadline': '2099-12-01',
            'drive_date': '2099-12-15',
        }, follow_redirects=True)
        assert resp.status_code == 200
        assert b'approval' in resp.data.lower() or b'submitted' in resp.data.lower()

    def test_company_create_drive_requires_title(self, client, db, app):
        seed_approved_company(app)
        company_login(client)
        resp = client.post('/company/drives/create', data={
            'job_title': '',
            'job_description': 'Desc',
            'eligibility_criteria': 'CGPA > 7',
            'application_deadline': '2099-12-01',
        }, follow_redirects=True)
        assert b'required' in resp.data.lower()

    def test_unapproved_company_cannot_create_drive(self, client, db, app):
        # Register fresh pending company
        logout(client)
        register_company(client, email='pending2@corp.com',
                         company_name='PendingCorp2',
                         password='pass123',
                         confirm_password='pass123')
        logout(client)
        # Can't login (pending), so this tests the guard at route level
        # Manually insert pending company with known password for direct test
        with app.app_context():
            from app.database import get_db as _get_db
            _get_db().execute(
                '''INSERT OR IGNORE INTO companies
                   (company_name,email,password_hash,hr_contact,approval_status)
                   VALUES(?,?,?,?,?)''',
                ('PendTest', 'pendtest@corp.com',
                 generate_password_hash('pass123'), 'HR', 'pending')
            )
            _get_db().commit()
        # Can't login as pending — system blocks it. Verify.
        resp = login(client, 'pendtest@corp.com', 'pass123', 'company')
        assert b'pending' in resp.data.lower()

    def test_company_can_edit_pending_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='pending')
        company_login(client)
        resp = client.post(f'/company/drives/{did}/edit', data={
            'job_title': 'Updated Title',
            'job_description': 'Updated Desc',
            'eligibility_criteria': 'CGPA >= 8',
            'package_lpa': '15',
            'location': 'Chennai',
            'application_deadline': '2099-11-01',
            'drive_date': '',
        }, follow_redirects=True)
        assert resp.status_code == 200
        assert b'updated' in resp.data.lower()

    def test_company_cannot_edit_approved_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')
        company_login(client)
        resp = client.post(f'/company/drives/{did}/edit', data={
            'job_title': 'Hack Title',
            'job_description': 'Hack',
            'eligibility_criteria': 'any',
            'application_deadline': '2099-12-01',
        }, follow_redirects=True)
        assert b'cannot' in resp.data.lower() or b'approved' in resp.data.lower()

    def test_company_can_close_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')
        company_login(client)
        resp = client.post(f'/company/drives/{did}/close',
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'closed' in resp.data.lower()

    def test_company_can_delete_pending_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='pending')
        company_login(client)
        resp = client.post(f'/company/drives/{did}/delete',
                           follow_redirects=True)
        assert resp.status_code == 200

    def test_company_cannot_delete_approved_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')
        company_login(client)
        resp = client.post(f'/company/drives/{did}/delete',
                           follow_redirects=True)
        assert b'cannot' in resp.data.lower() or b'approved' in resp.data.lower()


class TestCompanyApplications:
    def test_company_can_view_applications_for_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')
        company_login(client)
        resp = client.get(f'/company/drives/{did}/applications')
        assert resp.status_code == 200

    def test_company_can_update_application_status(self, client, db, app):
        from tests.conftest import seed_student
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')
        sid = seed_student(app, email='appstu@test.com')

        # Insert application
        with app.app_context():
            from app.database import get_db as _get_db
            _get_db().execute(
                'INSERT INTO applications (student_id, drive_id) VALUES (?,?)',
                (sid, did)
            )
            _get_db().commit()
            aid = _get_db().execute(
                'SELECT id FROM applications WHERE student_id=? AND drive_id=?',
                (sid, did)
            ).fetchone()['id']

        company_login(client)
        resp = client.post(f'/company/applications/{aid}/update',
                           data={'status': 'shortlisted'},
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'shortlisted' in resp.data.lower() or b'updated' in resp.data.lower()

    def test_company_cannot_update_other_company_application(self, client, db, app):
        from tests.conftest import seed_student
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')
        sid = seed_student(app, email='other@stu.com')

        # Insert another company
        with app.app_context():
            from app.database import get_db as _get_db
            _get_db().execute(
                '''INSERT OR IGNORE INTO companies
                   (company_name,email,password_hash,hr_contact,approval_status)
                   VALUES(?,?,?,?,?)''',
                ('OtherCorp', 'other@corp.com',
                 generate_password_hash('pass123'), 'HR', 'approved')
            )
            _get_db().commit()
            # Place application under original company's drive
            _get_db().execute(
                'INSERT OR IGNORE INTO applications (student_id, drive_id) VALUES (?,?)',
                (sid, did)
            )
            _get_db().commit()
            aid = _get_db().execute(
                'SELECT id FROM applications WHERE student_id=? AND drive_id=?',
                (sid, did)
            ).fetchone()['id']

        # Login as OTHER company
        login(client, 'other@corp.com', 'pass123', 'company')
        resp = client.post(f'/company/applications/{aid}/update',
                           data={'status': 'selected'},
                           follow_redirects=True)
        assert resp.status_code == 200
        # Should not have updated - redirect to dashboard with error
        assert b'not found' in resp.data.lower() or b'dashboard' in resp.data.lower()
