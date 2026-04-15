"""
Shared fixtures for the PlacePro test suite.
"""
import os
import pytest
from config import TestingConfig
from app import create_app
from app.database import get_db, init_db
from werkzeug.security import generate_password_hash


@pytest.fixture(scope='session')
def app():
    """Create application for testing."""
    test_app = create_app(TestingConfig)
    yield test_app
    # Cleanup test DB after session
    db_path = TestingConfig.DATABASE
    if os.path.exists(db_path):
        os.remove(db_path)


@pytest.fixture(scope='function')
def client(app):
    """A test client for the app."""
    return app.test_client()


@pytest.fixture(scope='function')
def db(app):
    """Provide a clean database for each test."""
    with app.app_context():
        init_db()
        database = get_db()
        # Seed admin
        database.execute(
            "INSERT OR REPLACE INTO admins (username, email, password_hash) VALUES (?,?,?)",
            ('admin', 'admin@test.edu', generate_password_hash('admin123'))
        )
        database.commit()
        yield database


def login(client, email, password, role):
    return client.post('/login', data={
        'email': email,
        'password': password,
        'role': role
    }, follow_redirects=True)


def logout(client):
    return client.get('/logout', follow_redirects=True)


def register_student(client, **kwargs):
    data = {
        'full_name': kwargs.get('full_name', 'Test Student'),
        'email': kwargs.get('email', 'student@test.com'),
        'password': kwargs.get('password', 'pass123'),
        'confirm_password': kwargs.get('confirm_password', 'pass123'),
        'roll_number': kwargs.get('roll_number', 'CS001'),
        'department': kwargs.get('department', 'Computer Science'),
        'cgpa': kwargs.get('cgpa', '8.0'),
        'phone': kwargs.get('phone', '9876543210'),
    }
    return client.post('/register/student', data=data, follow_redirects=True)


def register_company(client, **kwargs):
    data = {
        'company_name': kwargs.get('company_name', 'Test Corp'),
        'email': kwargs.get('email', 'company@test.com'),
        'password': kwargs.get('password', 'pass123'),
        'confirm_password': kwargs.get('confirm_password', 'pass123'),
        'hr_contact': kwargs.get('hr_contact', 'HR Manager'),
        'website': kwargs.get('website', 'https://testcorp.com'),
        'industry': kwargs.get('industry', 'Information Technology'),
        'description': kwargs.get('description', 'A test company'),
    }
    return client.post('/register/company', data=data, follow_redirects=True)


def seed_approved_company(app):
    """Insert an approved company directly into DB."""
    with app.app_context():
        db = get_db()
        db.execute(
            '''INSERT OR IGNORE INTO companies
               (company_name, email, password_hash, hr_contact, approval_status)
               VALUES (?,?,?,?,?)''',
            ('ApprovedCorp', 'approved@corp.com',
             generate_password_hash('pass123'), 'HR Head', 'approved')
        )
        db.commit()
        return db.execute(
            "SELECT id FROM companies WHERE email='approved@corp.com'"
        ).fetchone()['id']


def seed_student(app, email='stu@test.com', name='Student One'):
    """Insert a student directly into DB."""
    with app.app_context():
        db = get_db()
        db.execute(
            '''INSERT OR IGNORE INTO students
               (full_name, email, password_hash, roll_number, department, cgpa)
               VALUES (?,?,?,?,?,?)''',
            (name, email, generate_password_hash('pass123'), 'R001', 'CS', 8.5)
        )
        db.commit()
        return db.execute(
            f"SELECT id FROM students WHERE email='{email}'"
        ).fetchone()['id']


def seed_drive(app, company_id, status='approved'):
    """Insert a placement drive."""
    with app.app_context():
        db = get_db()
        db.execute(
            '''INSERT INTO placement_drives
               (company_id, job_title, job_description, eligibility_criteria,
                application_deadline, status)
               VALUES (?,?,?,?,?,?)''',
            (company_id, 'Software Engineer', 'Write code', 'CGPA >= 7',
             '2099-12-31', status)
        )
        db.commit()
        return db.execute(
            "SELECT id FROM placement_drives ORDER BY id DESC LIMIT 1"
        ).fetchone()['id']
