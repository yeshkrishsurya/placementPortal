from flask import (Blueprint, render_template, request, redirect,
                   url_for, session, flash)
from werkzeug.security import generate_password_hash, check_password_hash
from app.database import get_db

auth_bp = Blueprint('auth', __name__)


# ─── Home ────────────────────────────────────────────────────────────────────

@auth_bp.route('/')
def index():
    if 'user_id' in session:
        role = session.get('role')
        if role == 'admin':
            return redirect(url_for('admin.dashboard'))
        elif role == 'company':
            return redirect(url_for('company.dashboard'))
        elif role == 'student':
            return redirect(url_for('student.dashboard'))
    return render_template('index.html')


# ─── Login ───────────────────────────────────────────────────────────────────

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return _redirect_by_role()

    if request.method == 'POST':
        role = request.form.get('role')
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        db = get_db()
        user = None

        if role == 'admin':
            user = db.execute(
                'SELECT * FROM admins WHERE email = ?', (email,)
            ).fetchone()
        elif role == 'company':
            user = db.execute(
                'SELECT * FROM companies WHERE email = ? AND is_active = 1', (email,)
            ).fetchone()
            if user and user['approval_status'] == 'blacklisted':
                flash('Your account has been blacklisted. Contact admin.', 'danger')
                return render_template('auth/login.html')
            if user and user['approval_status'] != 'approved':
                flash('Your company registration is pending approval.', 'warning')
                return render_template('auth/login.html')
        elif role == 'student':
            user = db.execute(
                'SELECT * FROM students WHERE email = ?', (email,)
            ).fetchone()
            if user and user['is_blacklisted']:
                flash('Your account has been blacklisted. Contact admin.', 'danger')
                return render_template('auth/login.html')
            if user and not user['is_active']:
                flash('Your account is inactive. Contact admin.', 'warning')
                return render_template('auth/login.html')

        if user and check_password_hash(user['password_hash'], password):
            session.clear()
            session['user_id'] = user['id']
            session['role'] = role
            session['name'] = (
                user['username'] if role == 'admin'
                else user['company_name'] if role == 'company'
                else user['full_name']
            )
            flash(f'Welcome, {session["name"]}!', 'success')
            return _redirect_by_role()
        else:
            flash('Invalid credentials. Please try again.', 'danger')

    return render_template('auth/login.html')


def _redirect_by_role():
    role = session.get('role')
    if role == 'admin':
        return redirect(url_for('admin.dashboard'))
    elif role == 'company':
        return redirect(url_for('company.dashboard'))
    elif role == 'student':
        return redirect(url_for('student.dashboard'))
    return redirect(url_for('auth.login'))


# ─── Register Student ─────────────────────────────────────────────────────────

@auth_bp.route('/register/student', methods=['GET', 'POST'])
def register_student():
    if 'user_id' in session:
        return _redirect_by_role()

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        roll_number = request.form.get('roll_number', '').strip()
        department = request.form.get('department', '').strip()
        cgpa = request.form.get('cgpa', '')
        phone = request.form.get('phone', '').strip()

        errors = []
        if not full_name:
            errors.append('Full name is required.')
        if not email:
            errors.append('Email is required.')
        if len(password) < 6:
            errors.append('Password must be at least 6 characters.')
        if password != confirm:
            errors.append('Passwords do not match.')

        if not errors:
            db = get_db()
            if db.execute('SELECT id FROM students WHERE email = ?', (email,)).fetchone():
                errors.append('Email already registered.')
            if roll_number and db.execute(
                'SELECT id FROM students WHERE roll_number = ?', (roll_number,)
            ).fetchone():
                errors.append('Roll number already registered.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('auth/register_student.html')

        try:
            cgpa_val = float(cgpa) if cgpa else None
        except ValueError:
            cgpa_val = None

        db.execute(
            '''INSERT INTO students
               (full_name, email, password_hash, roll_number, department, cgpa, phone)
               VALUES (?, ?, ?, ?, ?, ?, ?)''',
            (full_name, email, generate_password_hash(password),
             roll_number or None, department or None, cgpa_val, phone or None)
        )
        db.commit()
        flash('Registration successful! You can now log in.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/register_student.html')


# ─── Register Company ─────────────────────────────────────────────────────────

@auth_bp.route('/register/company', methods=['GET', 'POST'])
def register_company():
    if 'user_id' in session:
        return _redirect_by_role()

    if request.method == 'POST':
        company_name = request.form.get('company_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        hr_contact = request.form.get('hr_contact', '').strip()
        website = request.form.get('website', '').strip()
        industry = request.form.get('industry', '').strip()
        description = request.form.get('description', '').strip()

        errors = []
        if not company_name:
            errors.append('Company name is required.')
        if not email:
            errors.append('Email is required.')
        if not hr_contact:
            errors.append('HR contact is required.')
        if len(password) < 6:
            errors.append('Password must be at least 6 characters.')
        if password != confirm:
            errors.append('Passwords do not match.')

        if not errors:
            db = get_db()
            if db.execute('SELECT id FROM companies WHERE email = ?', (email,)).fetchone():
                errors.append('Email already registered.')
            if db.execute(
                'SELECT id FROM companies WHERE company_name = ?', (company_name,)
            ).fetchone():
                errors.append('Company name already registered.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('auth/register_company.html')

        db.execute(
            '''INSERT INTO companies
               (company_name, email, password_hash, hr_contact, website, industry, description)
               VALUES (?, ?, ?, ?, ?, ?, ?)''',
            (company_name, email, generate_password_hash(password),
             hr_contact, website or None, industry or None, description or None)
        )
        db.commit()
        flash('Company registered! Await admin approval before logging in.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/register_company.html')


# ─── Logout ───────────────────────────────────────────────────────────────────

@auth_bp.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))
