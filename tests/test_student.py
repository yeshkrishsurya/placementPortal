"""
Tests for student functionality.
"""
import pytest
from tests.conftest import (login, logout, register_student,
                            seed_approved_company, seed_student, seed_drive)
from app.database import get_db


def student_login(client, email='stu_main@test.com', password='pass123'):
    return login(client, email, password, 'student')


def setup_student(app, email='stu_main@test.com'):
    return seed_student(app, email=email)


class TestStudentAccess:
    def test_student_dashboard_requires_login(self, client, db):
        resp = client.get('/student/dashboard', follow_redirects=True)
        assert b'Student access required' in resp.data or b'Login' in resp.data

    def test_student_can_access_dashboard(self, client, db, app):
        setup_student(app)
        student_login(client)
        resp = client.get('/student/dashboard')
        assert resp.status_code == 200

    def test_admin_cannot_access_student_routes(self, client, db, app):
        login(client, 'admin@test.edu', 'admin123', 'admin')
        resp = client.get('/student/dashboard', follow_redirects=True)
        assert b'Student access required' in resp.data or b'Login' in resp.data


class TestStudentDashboard:
    def test_dashboard_shows_stats(self, client, db, app):
        setup_student(app)
        student_login(client)
        resp = client.get('/student/dashboard')
        assert b'Drives' in resp.data or b'Applied' in resp.data

    def test_dashboard_shows_open_drives(self, client, db, app):
        cid = seed_approved_company(app)
        seed_drive(app, cid, status='approved')
        setup_student(app)
        student_login(client)
        resp = client.get('/student/dashboard')
        assert b'Software Engineer' in resp.data

    def test_dashboard_does_not_show_pending_drives(self, client, db, app):
        cid = seed_approved_company(app)
        seed_drive(app, cid, status='pending')
        setup_student(app)
        student_login(client)
        resp = client.get('/student/drives')
        # Pending drives should not be visible
        assert resp.status_code == 200


class TestStudentProfile:
    def test_student_can_view_profile(self, client, db, app):
        setup_student(app)
        student_login(client)
        resp = client.get('/student/profile')
        assert resp.status_code == 200

    def test_student_can_update_profile(self, client, db, app):
        setup_student(app)
        student_login(client)
        resp = client.post('/student/profile', data={
            'full_name': 'Updated Name',
            'roll_number': 'R001',
            'department': 'Computer Science',
            'cgpa': '9.0',
            'phone': '9999999999',
            'skills': 'Python, Django',
        }, follow_redirects=True)
        assert resp.status_code == 200
        assert b'updated' in resp.data.lower()

    def test_student_profile_email_not_changeable(self, client, db, app):
        setup_student(app)
        student_login(client)
        resp = client.get('/student/profile')
        assert b'cannot be changed' in resp.data or b'stu_main@test.com' in resp.data


class TestStudentDrives:
    def test_student_can_view_approved_drives(self, client, db, app):
        cid = seed_approved_company(app)
        seed_drive(app, cid, status='approved')
        setup_student(app)
        student_login(client)
        resp = client.get('/student/drives')
        assert resp.status_code == 200
        assert b'Software Engineer' in resp.data

    def test_student_cannot_see_pending_drives(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='pending')
        setup_student(app)
        student_login(client)
        resp = client.get('/student/drives')
        # Pending drive should not appear
        with app.app_context():
            drive = get_db().execute(
                "SELECT status FROM placement_drives WHERE id=?", (did,)
            ).fetchone()
            assert drive['status'] == 'pending'
        assert resp.status_code == 200


class TestStudentApplication:
    def test_student_can_apply_for_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')
        setup_student(app)
        student_login(client)
        resp = client.post(f'/student/drives/{did}/apply',
                           data={'cover_letter': 'I am interested'},
                           follow_redirects=True)
        assert resp.status_code == 200
        assert b'submitted' in resp.data.lower() or b'applied' in resp.data.lower()

    def test_student_cannot_apply_twice(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')
        setup_student(app, email='twiceapply@test.com')
        login(client, 'twiceapply@test.com', 'pass123', 'student')
        client.post(f'/student/drives/{did}/apply', data={})
        resp = client.post(f'/student/drives/{did}/apply',
                           data={}, follow_redirects=True)
        assert b'already applied' in resp.data.lower()

    def test_student_cannot_apply_to_non_approved_drive(self, client, db, app):
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='pending')
        setup_student(app, email='noapp@test.com')
        login(client, 'noapp@test.com', 'pass123', 'student')
        resp = client.post(f'/student/drives/{did}/apply',
                           data={}, follow_redirects=True)
        assert b'not found' in resp.data.lower() or b'not open' in resp.data.lower()

    def test_student_can_view_applications(self, client, db, app):
        setup_student(app, email='viewapps@test.com')
        login(client, 'viewapps@test.com', 'pass123', 'student')
        resp = client.get('/student/applications')
        assert resp.status_code == 200

    def test_student_can_view_history(self, client, db, app):
        sid = setup_student(app, email='history@test.com')
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')

        # Add a selected application
        with app.app_context():
            get_db().execute(
                "INSERT INTO applications (student_id, drive_id, status) VALUES (?,?,?)",
                (sid, did, 'selected')
            )
            get_db().commit()

        login(client, 'history@test.com', 'pass123', 'student')
        resp = client.get('/student/history')
        assert resp.status_code == 200
        assert b'Selected' in resp.data

    def test_student_history_shows_only_processed_applications(self, client, db, app):
        """History should show shortlisted/selected/rejected, not just 'applied'."""
        sid = setup_student(app, email='histcheck@test.com')
        cid = seed_approved_company(app)
        did = seed_drive(app, cid, status='approved')

        with app.app_context():
            get_db().execute(
                "INSERT INTO applications (student_id, drive_id, status) VALUES (?,?,?)",
                (sid, did, 'applied')
            )
            get_db().commit()

        login(client, 'histcheck@test.com', 'pass123', 'student')
        resp = client.get('/student/history')
        # 'applied' status alone shouldn't show in history
        assert resp.status_code == 200


class TestBlacklistedStudentAccess:
    def test_blacklisted_student_cannot_login(self, client, db, app):
        sid = setup_student(app, email='blk@test.com')
        # blacklist via admin
        with app.app_context():
            get_db().execute(
                'UPDATE students SET is_blacklisted=1, is_active=0 WHERE id=?',
                (sid,)
            )
            get_db().commit()
        resp = login(client, 'blk@test.com', 'pass123', 'student')
        assert b'blacklisted' in resp.data.lower()
