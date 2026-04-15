"""
Tests for admin functionality.
"""
import pytest
from tests.conftest import (login, logout, register_student,
                            register_company, seed_approved_company,
                            seed_student, seed_drive)


def admin_login(client):
    return login(client, 'admin@test.edu', 'admin123', 'admin')


class TestAdminAccess:
    def test_dashboard_requires_login(self, client, db):
        resp = client.get('/admin/dashboard', follow_redirects=True)
        assert b'Admin access required' in resp.data or b'Login' in resp.data

    def test_admin_can_access_dashboard(self, client, db, app):
        admin_login(client)
        resp = client.get('/admin/dashboard')
        assert resp.status_code == 200
        assert b'Dashboard' in resp.data

    def test_student_cannot_access_admin(self, client, db, app):
        register_student(client, email='notadmin@test.com')
        login(client, 'notadmin@test.com', 'pass123', 'student')
        resp = client.get('/admin/dashboard', follow_redirects=True)
        assert b'Admin access required' in resp.data or b'Login' in resp.data


class TestAdminDashboardStats:
    def test_dashboard_shows_stats(self, client, db, app):
        admin_login(client)
        resp = client.get('/admin/dashboard')
        assert b'Students' in resp.data or b'Companies' in resp.data
        assert resp.status_code == 200


class TestAdminCompanyManagement:
    def test_admin_can_list_companies(self, client, db, app):
        admin_login(client)
        resp = client.get('/admin/companies')
        assert resp.status_code == 200

    def test_admin_can_approve_company(self, client, db, app):
        # Register a company (pending)
        logout(client)
        register_company(client, email='toapprove@corp.com',
                         company_name='ToApproveCorp')
        logout(client)
        admin_login(client)

        # Get company id
        with app.app_context():
            from app.database import get_db as _get_db
            company = _get_db().execute(
                "SELECT id FROM companies WHERE email='toapprove@corp.com'"
            ).fetchone()
            cid = company['id']

        resp = client.post(f'/admin/companies/{cid}/approve',
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'approved' in resp.data.lower()

    def test_admin_can_reject_company(self, client, db, app):
        logout(client)
        register_company(client, email='toreject@corp.com',
                         company_name='ToRejectCorp')
        logout(client)
        admin_login(client)

        with app.app_context():
            from app.database import get_db as _get_db
            cid = _get_db().execute(
                "SELECT id FROM companies WHERE email='toreject@corp.com'"
            ).fetchone()['id']

        resp = client.post(f'/admin/companies/{cid}/reject',
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'rejected' in resp.data.lower()

    def test_admin_can_blacklist_company(self, client, db, app):
        cid = seed_approved_company(app)
        admin_login(client)
        resp = client.post(f'/admin/companies/{cid}/blacklist',
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'blacklisted' in resp.data.lower()

    def test_admin_can_delete_company(self, client, db, app):
        logout(client)
        register_company(client, email='todelete@corp.com',
                         company_name='ToDeleteCorp')
        logout(client)
        admin_login(client)
        with app.app_context():
            from app.database import get_db as _get_db
            cid = _get_db().execute(
                "SELECT id FROM companies WHERE email='todelete@corp.com'"
            ).fetchone()['id']
        resp = client.post(f'/admin/companies/{cid}/delete',
                           follow_redirects=True)
        assert resp.status_code == 200

    def test_admin_company_search(self, client, db, app):
        admin_login(client)
        resp = client.get('/admin/companies?q=corp')
        assert resp.status_code == 200

    def test_admin_company_detail(self, client, db, app):
        cid = seed_approved_company(app)
        admin_login(client)
        resp = client.get(f'/admin/companies/{cid}')
        assert resp.status_code == 200
        assert b'ApprovedCorp' in resp.data


class TestAdminStudentManagement:
    def test_admin_can_list_students(self, client, db, app):
        admin_login(client)
        resp = client.get('/admin/students')
        assert resp.status_code == 200

    def test_admin_can_blacklist_student(self, client, db, app):
        sid = seed_student(app, email='toblacklist@stu.com')
        admin_login(client)
        resp = client.post(f'/admin/students/{sid}/blacklist',
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'blacklisted' in resp.data.lower()

    def test_admin_can_activate_student(self, client, db, app):
        sid = seed_student(app, email='toactivate@stu.com')
        admin_login(client)
        # blacklist first
        client.post(f'/admin/students/{sid}/blacklist')
        resp = client.post(f'/admin/students/{sid}/activate',
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'activated' in resp.data.lower()

    def test_admin_can_delete_student(self, client, db, app):
        sid = seed_student(app, email='todel@stu.com')
        admin_login(client)
        resp = client.post(f'/admin/students/{sid}/delete',
                           follow_redirects=True)
        assert resp.status_code == 200

    def test_admin_student_search(self, client, db, app):
        admin_login(client)
        resp = client.get('/admin/students?q=student')
        assert resp.status_code == 200

    def test_admin_student_detail(self, client, db, app):
        sid = seed_student(app, email='detail@stu.com')
        admin_login(client)
        resp = client.get(f'/admin/students/{sid}')
        assert resp.status_code == 200


class TestAdminDriveManagement:
    def test_admin_can_list_drives(self, client, db, app):
        admin_login(client)
        resp = client.get('/admin/drives')
        assert resp.status_code == 200

    def test_admin_can_approve_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='pending')
        admin_login(client)
        resp = client.post(f'/admin/drives/{did}/approve',
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'approved' in resp.data.lower()

    def test_admin_can_reject_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='pending')
        admin_login(client)
        resp = client.post(f'/admin/drives/{did}/reject',
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'rejected' in resp.data.lower()

    def test_admin_can_close_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')
        admin_login(client)
        resp = client.post(f'/admin/drives/{did}/close',
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'closed' in resp.data.lower()

    def test_admin_drive_detail(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')
        admin_login(client)
        resp = client.get(f'/admin/drives/{did}')
        assert resp.status_code == 200
        assert b'Software Engineer' in resp.data

    def test_admin_filter_drives_by_status(self, client, db, app):
        admin_login(client)
        resp = client.get('/admin/drives?status=approved')
        assert resp.status_code == 200


class TestAdminEditFunctionality:
    def test_admin_can_view_student_edit_page(self, client, db, app):
        sid = seed_student(app, email='edit1@stu.com')
        admin_login(client)
        resp = client.get(f'/admin/students/{sid}/edit')
        assert resp.status_code == 200
        assert b'Edit Student' in resp.data

    def test_admin_can_edit_student(self, client, db, app):
        sid = seed_student(app, email='edit2@stu.com')
        admin_login(client)
        resp = client.post(f'/admin/students/{sid}/edit', data={
            'full_name': 'Edited Name',
            'roll_number': 'ED001',
            'department': 'Electronics',
            'cgpa': '9.2',
            'phone': '9876500000',
            'skills': 'C++, Python',
        }, follow_redirects=True)
        assert resp.status_code == 200
        assert b'updated' in resp.data.lower()

    def test_admin_can_view_company_edit_page(self, client, db, app):
        cid = seed_approved_company(app)
        admin_login(client)
        resp = client.get(f'/admin/companies/{cid}/edit')
        assert resp.status_code == 200
        assert b'Edit Company' in resp.data

    def test_admin_can_edit_company(self, client, db, app):
        cid = seed_approved_company(app)
        admin_login(client)
        resp = client.post(f'/admin/companies/{cid}/edit', data={
            'company_name': 'ApprovedCorp',  # keep same name
            'hr_contact': 'New HR Person',
            'website': 'https://updated.com',
            'industry': 'Finance',
            'description': 'Updated description',
        }, follow_redirects=True)
        assert resp.status_code == 200
        assert b'updated' in resp.data.lower()


class TestAdminApplications:
    def test_admin_can_view_applications(self, client, db, app):
        admin_login(client)
        resp = client.get('/admin/applications')
        assert resp.status_code == 200

    def test_admin_filter_applications_by_status(self, client, db, app):
        admin_login(client)
        resp = client.get('/admin/applications?status=selected')
        assert resp.status_code == 200
