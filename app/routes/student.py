import os
from flask import (Blueprint, render_template, request, redirect,
                   url_for, session, flash, current_app)
from werkzeug.utils import secure_filename
from app.database import get_db
from functools import wraps

student_bp = Blueprint('student', __name__)


def student_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('role') != 'student':
            flash('Student access required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


def get_current_student():
    db = get_db()
    return db.execute(
        'SELECT * FROM students WHERE id=?', (session['user_id'],)
    ).fetchone()


def allowed_file(filename):
    allowed = current_app.config.get('ALLOWED_EXTENSIONS', {'pdf', 'doc', 'docx'})
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed


# ─── Dashboard ────────────────────────────────────────────────────────────────

@student_bp.route('/dashboard')
@student_required
def dashboard():
    db = get_db()
    student = get_current_student()

    approved_drives = db.execute(
        '''SELECT pd.*, c.company_name,
           (SELECT id FROM applications WHERE student_id=? AND drive_id=pd.id) as applied_id
           FROM placement_drives pd
           JOIN companies c ON pd.company_id = c.id
           WHERE pd.status='approved'
           ORDER BY pd.application_deadline ASC''',
        (student['id'],)
    ).fetchall()

    my_applications = db.execute(
        '''SELECT a.*, pd.job_title, c.company_name, pd.status as drive_status
           FROM applications a
           JOIN placement_drives pd ON a.drive_id = pd.id
           JOIN companies c ON pd.company_id = c.id
           WHERE a.student_id=? ORDER BY a.application_date DESC''',
        (student['id'],)
    ).fetchall()

    stats = {
        'total_drives': len(approved_drives),
        'applied': len(my_applications),
        'shortlisted': sum(1 for a in my_applications if a['status'] == 'shortlisted'),
        'selected': sum(1 for a in my_applications if a['status'] == 'selected'),
    }

    return render_template('student/dashboard.html', student=student,
                           drives=approved_drives, applications=my_applications,
                           stats=stats)


# ─── Profile ──────────────────────────────────────────────────────────────────

@student_bp.route('/profile', methods=['GET', 'POST'])
@student_required
def profile():
    db = get_db()
    student = get_current_student()

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        department = request.form.get('department', '').strip()
        cgpa = request.form.get('cgpa', '')
        phone = request.form.get('phone', '').strip()
        skills = request.form.get('skills', '').strip()
        roll_number = request.form.get('roll_number', '').strip()

        try:
            cgpa_val = float(cgpa) if cgpa else None
        except ValueError:
            cgpa_val = None

        # Handle resume upload
        resume_path = student['resume_path']
        if 'resume' in request.files:
            file = request.files['resume']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(
                    f"student_{student['id']}_{file.filename}"
                )
                upload_folder = current_app.config['UPLOAD_FOLDER']
                os.makedirs(upload_folder, exist_ok=True)
                file.save(os.path.join(upload_folder, filename))
                resume_path = filename
            elif file and file.filename:
                flash('Invalid file type. Only PDF, DOC, DOCX allowed.', 'danger')
                return render_template('student/profile.html', student=student)

        # Check roll number uniqueness (excluding self)
        if roll_number:
            existing = db.execute(
                'SELECT id FROM students WHERE roll_number=? AND id!=?',
                (roll_number, student['id'])
            ).fetchone()
            if existing:
                flash('Roll number already in use.', 'danger')
                return render_template('student/profile.html', student=student)

        db.execute(
            '''UPDATE students SET full_name=?, department=?, cgpa=?, phone=?,
               skills=?, roll_number=?, resume_path=? WHERE id=?''',
            (full_name, department or None, cgpa_val, phone or None,
             skills or None, roll_number or None, resume_path, student['id'])
        )
        db.commit()
        session['name'] = full_name
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('student.profile'))

    return render_template('student/profile.html', student=student)


# ─── View Drives ──────────────────────────────────────────────────────────────

@student_bp.route('/drives')
@student_required
def drives():
    db = get_db()
    student = get_current_student()
    drives_list = db.execute(
        '''SELECT pd.*, c.company_name,
           (SELECT id FROM applications WHERE student_id=? AND drive_id=pd.id) as applied_id
           FROM placement_drives pd
           JOIN companies c ON pd.company_id = c.id
           WHERE pd.status='approved'
           ORDER BY pd.application_deadline ASC''',
        (student['id'],)
    ).fetchall()
    return render_template('student/drives.html', drives=drives_list, student=student)


# ─── Apply for Drive ──────────────────────────────────────────────────────────

@student_bp.route('/drives/<int:drive_id>/apply', methods=['POST'])
@student_required
def apply(drive_id):
    db = get_db()
    student = get_current_student()

    drive = db.execute(
        "SELECT * FROM placement_drives WHERE id=? AND status='approved'",
        (drive_id,)
    ).fetchone()
    if not drive:
        flash('Drive not found or not open for applications.', 'danger')
        return redirect(url_for('student.drives'))

    existing = db.execute(
        'SELECT id FROM applications WHERE student_id=? AND drive_id=?',
        (student['id'], drive_id)
    ).fetchone()
    if existing:
        flash('You have already applied for this drive.', 'warning')
        return redirect(url_for('student.drives'))

    cover_letter = request.form.get('cover_letter', '').strip()
    db.execute(
        'INSERT INTO applications (student_id, drive_id, cover_letter) VALUES (?, ?, ?)',
        (student['id'], drive_id, cover_letter or None)
    )
    db.commit()
    flash('Application submitted successfully!', 'success')
    return redirect(url_for('student.applications'))


# ─── My Applications ──────────────────────────────────────────────────────────

@student_bp.route('/applications')
@student_required
def applications():
    db = get_db()
    student = get_current_student()
    apps = db.execute(
        '''SELECT a.*, pd.job_title, pd.location, pd.package_lpa,
           pd.drive_date, pd.status as drive_status,
           c.company_name
           FROM applications a
           JOIN placement_drives pd ON a.drive_id = pd.id
           JOIN companies c ON pd.company_id = c.id
           WHERE a.student_id=? ORDER BY a.application_date DESC''',
        (student['id'],)
    ).fetchall()
    return render_template('student/applications.html', applications=apps,
                           student=student)


# ─── Placement History ────────────────────────────────────────────────────────

@student_bp.route('/history')
@student_required
def history():
    db = get_db()
    student = get_current_student()
    history = db.execute(
        '''SELECT a.*, pd.job_title, pd.location, pd.package_lpa,
           pd.drive_date, c.company_name
           FROM applications a
           JOIN placement_drives pd ON a.drive_id = pd.id
           JOIN companies c ON pd.company_id = c.id
           WHERE a.student_id=? AND a.status IN ('selected','rejected','shortlisted')
           ORDER BY a.application_date DESC''',
        (student['id'],)
    ).fetchall()
    return render_template('student/history.html', history=history, student=student)
