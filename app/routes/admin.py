from flask import (Blueprint, render_template, request, redirect,
                   url_for, session, flash)
from app.database import get_db
from functools import wraps

admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('role') != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


# ─── Dashboard ────────────────────────────────────────────────────────────────

@admin_bp.route('/dashboard')
@admin_required
def dashboard():
    db = get_db()
    stats = {
        'total_students': db.execute('SELECT COUNT(*) FROM students').fetchone()[0],
        'total_companies': db.execute(
            "SELECT COUNT(*) FROM companies WHERE approval_status='approved'"
        ).fetchone()[0],
        'pending_companies': db.execute(
            "SELECT COUNT(*) FROM companies WHERE approval_status='pending'"
        ).fetchone()[0],
        'total_drives': db.execute('SELECT COUNT(*) FROM placement_drives').fetchone()[0],
        'approved_drives': db.execute(
            "SELECT COUNT(*) FROM placement_drives WHERE status='approved'"
        ).fetchone()[0],
        'pending_drives': db.execute(
            "SELECT COUNT(*) FROM placement_drives WHERE status='pending'"
        ).fetchone()[0],
        'total_applications': db.execute('SELECT COUNT(*) FROM applications').fetchone()[0],
        'selected_students': db.execute(
            "SELECT COUNT(*) FROM applications WHERE status='selected'"
        ).fetchone()[0],
    }

    recent_companies = db.execute(
        "SELECT * FROM companies WHERE approval_status='pending' ORDER BY created_at DESC LIMIT 5"
    ).fetchall()
    recent_drives = db.execute(
        """SELECT pd.*, c.company_name FROM placement_drives pd
           JOIN companies c ON pd.company_id = c.id
           WHERE pd.status='pending' ORDER BY pd.created_at DESC LIMIT 5"""
    ).fetchall()

    return render_template('admin/dashboard.html', stats=stats,
                           recent_companies=recent_companies,
                           recent_drives=recent_drives)


# ─── Companies ────────────────────────────────────────────────────────────────

@admin_bp.route('/companies')
@admin_required
def companies():
    db = get_db()
    search = request.args.get('q', '').strip()
    status_filter = request.args.get('status', '')

    query = 'SELECT * FROM companies WHERE 1=1'
    params = []
    if search:
        query += ' AND (company_name LIKE ? OR email LIKE ? OR CAST(id AS TEXT) LIKE ?)'
        params += [f'%{search}%', f'%{search}%', f'%{search}%']
    if status_filter:
        query += ' AND approval_status = ?'
        params.append(status_filter)
    query += ' ORDER BY created_at DESC'

    companies_list = db.execute(query, params).fetchall()
    return render_template('admin/companies.html', companies=companies_list,
                           search=search, status_filter=status_filter)


@admin_bp.route('/companies/<int:company_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_company(company_id):
    db = get_db()
    company = db.execute('SELECT * FROM companies WHERE id=?', (company_id,)).fetchone()
    if not company:
        flash('Company not found.', 'danger')
        return redirect(url_for('admin.companies'))

    if request.method == 'POST':
        company_name = request.form.get('company_name', '').strip()
        hr_contact = request.form.get('hr_contact', '').strip()
        website = request.form.get('website', '').strip()
        industry = request.form.get('industry', '').strip()
        description = request.form.get('description', '').strip()

        if not company_name:
            flash('Company name is required.', 'danger')
            return render_template('admin/edit_company.html', company=company)

        existing = db.execute(
            'SELECT id FROM companies WHERE company_name=? AND id!=?',
            (company_name, company_id)
        ).fetchone()
        if existing:
            flash('Company name already in use.', 'danger')
            return render_template('admin/edit_company.html', company=company)

        db.execute(
            '''UPDATE companies SET company_name=?, hr_contact=?, website=?,
               industry=?, description=? WHERE id=?''',
            (company_name, hr_contact, website or None,
             industry or None, description or None, company_id)
        )
        db.commit()
        flash('Company updated successfully.', 'success')
        return redirect(url_for('admin.company_detail', company_id=company_id))

    return render_template('admin/edit_company.html', company=company)


@admin_bp.route('/companies/<int:company_id>/approve', methods=['POST'])
@admin_required
def approve_company(company_id):
    db = get_db()
    db.execute(
        "UPDATE companies SET approval_status='approved' WHERE id=?", (company_id,)
    )
    db.commit()
    flash('Company approved successfully.', 'success')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/companies/<int:company_id>/reject', methods=['POST'])
@admin_required
def reject_company(company_id):
    db = get_db()
    db.execute(
        "UPDATE companies SET approval_status='rejected' WHERE id=?", (company_id,)
    )
    db.commit()
    flash('Company rejected.', 'warning')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/companies/<int:company_id>/blacklist', methods=['POST'])
@admin_required
def blacklist_company(company_id):
    db = get_db()
    db.execute(
        "UPDATE companies SET approval_status='blacklisted', is_active=0 WHERE id=?",
        (company_id,)
    )
    db.commit()
    flash('Company blacklisted.', 'danger')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/companies/<int:company_id>/delete', methods=['POST'])
@admin_required
def delete_company(company_id):
    db = get_db()
    db.execute('DELETE FROM companies WHERE id=?', (company_id,))
    db.commit()
    flash('Company deleted.', 'info')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/companies/<int:company_id>')
@admin_required
def company_detail(company_id):
    db = get_db()
    company = db.execute('SELECT * FROM companies WHERE id=?', (company_id,)).fetchone()
    if not company:
        flash('Company not found.', 'danger')
        return redirect(url_for('admin.companies'))
    drives = db.execute(
        'SELECT * FROM placement_drives WHERE company_id=? ORDER BY created_at DESC',
        (company_id,)
    ).fetchall()
    return render_template('admin/company_detail.html', company=company, drives=drives)


# ─── Students ─────────────────────────────────────────────────────────────────

@admin_bp.route('/students')
@admin_required
def students():
    db = get_db()
    search = request.args.get('q', '').strip()

    query = 'SELECT * FROM students WHERE 1=1'
    params = []
    if search:
        query += ' AND (full_name LIKE ? OR email LIKE ? OR roll_number LIKE ? OR CAST(id AS TEXT) LIKE ? OR phone LIKE ?)'
        params += [f'%{search}%'] * 5
    query += ' ORDER BY created_at DESC'

    students_list = db.execute(query, params).fetchall()
    return render_template('admin/students.html', students=students_list, search=search)


@admin_bp.route('/students/<int:student_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_student(student_id):
    db = get_db()
    student = db.execute('SELECT * FROM students WHERE id=?', (student_id,)).fetchone()
    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('admin.students'))

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        roll_number = request.form.get('roll_number', '').strip()
        department = request.form.get('department', '').strip()
        phone = request.form.get('phone', '').strip()
        cgpa = request.form.get('cgpa', '')
        skills = request.form.get('skills', '').strip()

        try:
            cgpa_val = float(cgpa) if cgpa else None
        except ValueError:
            cgpa_val = None

        if roll_number:
            existing = db.execute(
                'SELECT id FROM students WHERE roll_number=? AND id!=?',
                (roll_number, student_id)
            ).fetchone()
            if existing:
                flash('Roll number already in use by another student.', 'danger')
                return render_template('admin/edit_student.html', student=student)

        db.execute(
            '''UPDATE students SET full_name=?, roll_number=?, department=?,
               phone=?, cgpa=?, skills=? WHERE id=?''',
            (full_name, roll_number or None, department or None,
             phone or None, cgpa_val, skills or None, student_id)
        )
        db.commit()
        flash('Student updated successfully.', 'success')
        return redirect(url_for('admin.student_detail', student_id=student_id))

    return render_template('admin/edit_student.html', student=student)


@admin_bp.route('/students/<int:student_id>/blacklist', methods=['POST'])
@admin_required
def blacklist_student(student_id):
    db = get_db()
    db.execute(
        'UPDATE students SET is_blacklisted=1, is_active=0 WHERE id=?', (student_id,)
    )
    db.commit()
    flash('Student blacklisted.', 'danger')
    return redirect(url_for('admin.students'))


@admin_bp.route('/students/<int:student_id>/activate', methods=['POST'])
@admin_required
def activate_student(student_id):
    db = get_db()
    db.execute(
        'UPDATE students SET is_blacklisted=0, is_active=1 WHERE id=?', (student_id,)
    )
    db.commit()
    flash('Student account activated.', 'success')
    return redirect(url_for('admin.students'))


@admin_bp.route('/students/<int:student_id>/delete', methods=['POST'])
@admin_required
def delete_student(student_id):
    db = get_db()
    db.execute('DELETE FROM students WHERE id=?', (student_id,))
    db.commit()
    flash('Student deleted.', 'info')
    return redirect(url_for('admin.students'))


@admin_bp.route('/students/<int:student_id>')
@admin_required
def student_detail(student_id):
    db = get_db()
    student = db.execute('SELECT * FROM students WHERE id=?', (student_id,)).fetchone()
    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('admin.students'))
    applications = db.execute(
        '''SELECT a.*, pd.job_title, c.company_name
           FROM applications a
           JOIN placement_drives pd ON a.drive_id = pd.id
           JOIN companies c ON pd.company_id = c.id
           WHERE a.student_id=? ORDER BY a.application_date DESC''',
        (student_id,)
    ).fetchall()
    return render_template('admin/student_detail.html', student=student,
                           applications=applications)


# ─── Drives ───────────────────────────────────────────────────────────────────

@admin_bp.route('/drives')
@admin_required
def drives():
    db = get_db()
    status_filter = request.args.get('status', '')
    query = '''SELECT pd.*, c.company_name FROM placement_drives pd
               JOIN companies c ON pd.company_id = c.id WHERE 1=1'''
    params = []
    if status_filter:
        query += ' AND pd.status = ?'
        params.append(status_filter)
    query += ' ORDER BY pd.created_at DESC'
    drives_list = db.execute(query, params).fetchall()
    return render_template('admin/drives.html', drives=drives_list,
                           status_filter=status_filter)


@admin_bp.route('/drives/<int:drive_id>/approve', methods=['POST'])
@admin_required
def approve_drive(drive_id):
    db = get_db()
    db.execute("UPDATE placement_drives SET status='approved' WHERE id=?", (drive_id,))
    db.commit()
    flash('Drive approved.', 'success')
    return redirect(url_for('admin.drives'))


@admin_bp.route('/drives/<int:drive_id>/reject', methods=['POST'])
@admin_required
def reject_drive(drive_id):
    db = get_db()
    db.execute("UPDATE placement_drives SET status='rejected' WHERE id=?", (drive_id,))
    db.commit()
    flash('Drive rejected.', 'warning')
    return redirect(url_for('admin.drives'))


@admin_bp.route('/drives/<int:drive_id>/close', methods=['POST'])
@admin_required
def close_drive(drive_id):
    db = get_db()
    db.execute("UPDATE placement_drives SET status='closed' WHERE id=?", (drive_id,))
    db.commit()
    flash('Drive closed.', 'info')
    return redirect(url_for('admin.drives'))


@admin_bp.route('/drives/<int:drive_id>')
@admin_required
def drive_detail(drive_id):
    db = get_db()
    drive = db.execute(
        '''SELECT pd.*, c.company_name FROM placement_drives pd
           JOIN companies c ON pd.company_id = c.id WHERE pd.id=?''',
        (drive_id,)
    ).fetchone()
    if not drive:
        flash('Drive not found.', 'danger')
        return redirect(url_for('admin.drives'))
    applications = db.execute(
        '''SELECT a.*, s.full_name, s.email, s.roll_number, s.cgpa, s.department
           FROM applications a JOIN students s ON a.student_id = s.id
           WHERE a.drive_id=? ORDER BY a.application_date''',
        (drive_id,)
    ).fetchall()
    return render_template('admin/drive_detail.html', drive=drive,
                           applications=applications)


# ─── All Applications ─────────────────────────────────────────────────────────

@admin_bp.route('/applications')
@admin_required
def applications():
    db = get_db()
    status_filter = request.args.get('status', '')
    query = '''SELECT a.*, s.full_name, s.roll_number, pd.job_title, c.company_name
               FROM applications a
               JOIN students s ON a.student_id = s.id
               JOIN placement_drives pd ON a.drive_id = pd.id
               JOIN companies c ON pd.company_id = c.id
               WHERE 1=1'''
    params = []
    if status_filter:
        query += ' AND a.status = ?'
        params.append(status_filter)
    query += ' ORDER BY a.application_date DESC'
    apps = db.execute(query, params).fetchall()
    return render_template('admin/applications.html', applications=apps,
                           status_filter=status_filter)
