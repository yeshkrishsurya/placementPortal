from flask import (Blueprint, render_template, request, redirect,
                   url_for, session, flash)
from app.database import get_db
from functools import wraps

company_bp = Blueprint('company', __name__)


def company_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('role') != 'company':
            flash('Company access required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


def get_current_company():
    db = get_db()
    return db.execute(
        'SELECT * FROM companies WHERE id=?', (session['user_id'],)
    ).fetchone()


# ─── Dashboard ────────────────────────────────────────────────────────────────

@company_bp.route('/dashboard')
@company_required
def dashboard():
    db = get_db()
    company = get_current_company()
    drives = db.execute(
        '''SELECT pd.*,
           (SELECT COUNT(*) FROM applications WHERE drive_id=pd.id) as applicant_count
           FROM placement_drives pd WHERE pd.company_id=?
           ORDER BY pd.created_at DESC''',
        (company['id'],)
    ).fetchall()
    stats = {
        'total_drives': len(drives),
        'approved_drives': sum(1 for d in drives if d['status'] == 'approved'),
        'total_applicants': sum(d['applicant_count'] for d in drives),
    }
    return render_template('company/dashboard.html', company=company,
                           drives=drives, stats=stats)


# ─── Profile ──────────────────────────────────────────────────────────────────

@company_bp.route('/profile', methods=['GET', 'POST'])
@company_required
def profile():
    db = get_db()
    company = get_current_company()

    if request.method == 'POST':
        hr_contact = request.form.get('hr_contact', '').strip()
        website = request.form.get('website', '').strip()
        industry = request.form.get('industry', '').strip()
        description = request.form.get('description', '').strip()

        db.execute(
            '''UPDATE companies SET hr_contact=?, website=?, industry=?, description=?
               WHERE id=?''',
            (hr_contact, website or None, industry or None, description or None,
             company['id'])
        )
        db.commit()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('company.profile'))

    return render_template('company/profile.html', company=company)


# ─── Placement Drives ─────────────────────────────────────────────────────────

@company_bp.route('/drives')
@company_required
def drives():
    db = get_db()
    company = get_current_company()
    drives_list = db.execute(
        '''SELECT pd.*,
           (SELECT COUNT(*) FROM applications WHERE drive_id=pd.id) as applicant_count
           FROM placement_drives pd WHERE pd.company_id=?
           ORDER BY pd.created_at DESC''',
        (company['id'],)
    ).fetchall()
    return render_template('company/drives.html', drives=drives_list, company=company)


@company_bp.route('/drives/create', methods=['GET', 'POST'])
@company_required
def create_drive():
    company = get_current_company()
    if company['approval_status'] != 'approved':
        flash('Your company must be approved before creating drives.', 'warning')
        return redirect(url_for('company.dashboard'))

    if request.method == 'POST':
        job_title = request.form.get('job_title', '').strip()
        job_description = request.form.get('job_description', '').strip()
        eligibility = request.form.get('eligibility_criteria', '').strip()
        package = request.form.get('package_lpa', '')
        location = request.form.get('location', '').strip()
        deadline = request.form.get('application_deadline', '')
        drive_date = request.form.get('drive_date', '')

        errors = []
        if not job_title:
            errors.append('Job title is required.')
        if not job_description:
            errors.append('Job description is required.')
        if not eligibility:
            errors.append('Eligibility criteria is required.')
        if not deadline:
            errors.append('Application deadline is required.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('company/create_drive.html', company=company)

        try:
            pkg = float(package) if package else None
        except ValueError:
            pkg = None

        db = get_db()
        db.execute(
            '''INSERT INTO placement_drives
               (company_id, job_title, job_description, eligibility_criteria,
                package_lpa, location, application_deadline, drive_date)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (company['id'], job_title, job_description, eligibility,
             pkg, location or None, deadline, drive_date or None)
        )
        db.commit()
        flash('Placement drive submitted for admin approval.', 'success')
        return redirect(url_for('company.drives'))

    return render_template('company/create_drive.html', company=company)


@company_bp.route('/drives/<int:drive_id>/edit', methods=['GET', 'POST'])
@company_required
def edit_drive(drive_id):
    db = get_db()
    company = get_current_company()
    drive = db.execute(
        'SELECT * FROM placement_drives WHERE id=? AND company_id=?',
        (drive_id, company['id'])
    ).fetchone()
    if not drive:
        flash('Drive not found.', 'danger')
        return redirect(url_for('company.drives'))
    if drive['status'] == 'approved':
        flash('Approved drives cannot be edited. Contact admin.', 'warning')
        return redirect(url_for('company.drives'))

    if request.method == 'POST':
        job_title = request.form.get('job_title', '').strip()
        job_description = request.form.get('job_description', '').strip()
        eligibility = request.form.get('eligibility_criteria', '').strip()
        package = request.form.get('package_lpa', '')
        location = request.form.get('location', '').strip()
        deadline = request.form.get('application_deadline', '')
        drive_date = request.form.get('drive_date', '')

        try:
            pkg = float(package) if package else None
        except ValueError:
            pkg = None

        db.execute(
            '''UPDATE placement_drives SET job_title=?, job_description=?,
               eligibility_criteria=?, package_lpa=?, location=?,
               application_deadline=?, drive_date=? WHERE id=?''',
            (job_title, job_description, eligibility, pkg, location or None,
             deadline, drive_date or None, drive_id)
        )
        db.commit()
        flash('Drive updated.', 'success')
        return redirect(url_for('company.drives'))

    return render_template('company/edit_drive.html', drive=drive, company=company)


@company_bp.route('/drives/<int:drive_id>/close', methods=['POST'])
@company_required
def close_drive(drive_id):
    db = get_db()
    company = get_current_company()
    drive = db.execute(
        'SELECT * FROM placement_drives WHERE id=? AND company_id=?',
        (drive_id, company['id'])
    ).fetchone()
    if not drive:
        flash('Drive not found.', 'danger')
        return redirect(url_for('company.drives'))
    db.execute("UPDATE placement_drives SET status='closed' WHERE id=?", (drive_id,))
    db.commit()
    flash('Drive closed.', 'info')
    return redirect(url_for('company.drives'))


@company_bp.route('/drives/<int:drive_id>/delete', methods=['POST'])
@company_required
def delete_drive(drive_id):
    db = get_db()
    company = get_current_company()
    drive = db.execute(
        'SELECT * FROM placement_drives WHERE id=? AND company_id=?',
        (drive_id, company['id'])
    ).fetchone()
    if not drive:
        flash('Drive not found.', 'danger')
        return redirect(url_for('company.drives'))
    if drive['status'] == 'approved':
        flash('Cannot delete an approved drive. Close it first.', 'warning')
        return redirect(url_for('company.drives'))
    db.execute('DELETE FROM placement_drives WHERE id=?', (drive_id,))
    db.commit()
    flash('Drive deleted.', 'info')
    return redirect(url_for('company.drives'))


# ─── Applications ─────────────────────────────────────────────────────────────

@company_bp.route('/drives/<int:drive_id>/applications')
@company_required
def drive_applications(drive_id):
    db = get_db()
    company = get_current_company()
    drive = db.execute(
        'SELECT * FROM placement_drives WHERE id=? AND company_id=?',
        (drive_id, company['id'])
    ).fetchone()
    if not drive:
        flash('Drive not found.', 'danger')
        return redirect(url_for('company.drives'))

    applications = db.execute(
        '''SELECT a.*, s.full_name, s.email, s.roll_number, s.cgpa,
           s.department, s.phone, s.skills, s.resume_path
           FROM applications a JOIN students s ON a.student_id = s.id
           WHERE a.drive_id=? ORDER BY a.application_date''',
        (drive_id,)
    ).fetchall()
    return render_template('company/applications.html', drive=drive,
                           applications=applications, company=company)


@company_bp.route('/applications/<int:app_id>/update', methods=['POST'])
@company_required
def update_application(app_id):
    db = get_db()
    company = get_current_company()
    new_status = request.form.get('status')
    allowed = ('shortlisted', 'selected', 'rejected', 'applied')
    if new_status not in allowed:
        flash('Invalid status.', 'danger')
        return redirect(url_for('company.dashboard'))

    # Verify application belongs to this company's drive
    app = db.execute(
        '''SELECT a.*, pd.company_id FROM applications a
           JOIN placement_drives pd ON a.drive_id = pd.id WHERE a.id=?''',
        (app_id,)
    ).fetchone()
    if not app or app['company_id'] != company['id']:
        flash('Application not found.', 'danger')
        return redirect(url_for('company.dashboard'))

    db.execute('UPDATE applications SET status=? WHERE id=?', (new_status, app_id))
    db.commit()
    flash(f'Application status updated to {new_status}.', 'success')
    return redirect(url_for('company.drive_applications', drive_id=app['drive_id']))
