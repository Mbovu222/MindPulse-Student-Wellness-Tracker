# routes/admin.py
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from models import db, Admin, Student, Counsellor, User, Appointment, AuditLog, ConsentLog
from utils.decorators import role_required
from utils.audit import log_audit
from datetime import datetime, timedelta
from services.email_service import EmailService
admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


@admin_bp.route('/dashboard')
@login_required
@role_required('admin')
def dashboard():
    total_students = Student.query.count()
    total_counsellors = Counsellor.query.count()
    total_appointments_today = Appointment.query.filter(
        db.func.date(Appointment.scheduled_time) == datetime.utcnow().date()
    ).count()

    recent_audit_logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(20).all()

    return render_template('admin/dashboard.html',
                           total_students=total_students,
                           total_counsellors=total_counsellors,
                           total_appointments_today=total_appointments_today,
                           audit_logs=recent_audit_logs)


@admin_bp.route('/students')
@login_required
@role_required('admin')
def manage_students():
    students = Student.query.all()
    return render_template('admin/students.html', students=students)


@admin_bp.route('/counsellors')
@login_required
@role_required('admin')
def manage_counsellors():
    counsellors = Counsellor.query.all()
    return render_template('admin/counsellors.html', counsellors=counsellors)


@admin_bp.route('/add-counsellor', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def add_counsellor():
    if request.method == 'POST':
        email = request.form.get('email').strip().lower()
        first_name = request.form.get('first_name').strip()
        last_name = request.form.get('last_name').strip()
        employee_number = request.form.get('employee_number').strip()
        gender = request.form.get('gender')
        specialization = request.form.get('specialization', '').strip()
        max_daily = request.form.get('max_daily', type=int, default=8)

        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'danger')
            return redirect(request.url)

        if Counsellor.query.filter_by(employee_number=employee_number).first():
            flash('Employee number already exists.', 'danger')
            return redirect(request.url)

        counsellor = Counsellor(
            email=email,
            first_name=first_name,
            last_name=last_name,
            employee_number=employee_number,
            gender=gender,
            specialization=specialization,
            max_daily_appointments=max_daily,
            role='counsellor'
        )
        counsellor.set_password('TempPass123!')

        db.session.add(counsellor)
        db.session.commit()
        EmailService.send_account_created_email(counsellor, temporary_password='TempPass123!')
        log_audit(current_user.id, 'create_counsellor', 'counsellor', counsellor.id)
        flash('Counsellor added successfully. Temporary password: TempPass123!', 'success')
        return redirect(url_for('admin.manage_counsellors'))

    return render_template('admin/add_counsellor.html')


@admin_bp.route('/reset-password/<int:user_id>', methods=['POST'])
@login_required
@role_required('admin')
def reset_password(user_id):
    user = User.query.get_or_404(user_id)
    temp_password = 'ResetPass123!'
    user.set_password(temp_password)
    db.session.commit()
    EmailService.send_password_reset_email(user, temp_password)
    log_audit(current_user.id, 'reset_password', 'user', user.id)
    flash(f'Password reset successfully. Temporary password: {temp_password}', 'success')
    return redirect(request.referrer or url_for('admin.dashboard'))


@admin_bp.route('/book-for-student', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def book_for_student():
    if request.method == 'POST':
        student_id = request.form.get('student_id', type=int)
        counsellor_id = request.form.get('counsellor_id', type=int)
        date_str = request.form.get('date')
        time_str = request.form.get('time')
        session_type = request.form.get('session_type')

        scheduled_time = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")

        from services.booking_service import BookingService
        appointment = BookingService.create_appointment(
            student_id=student_id,
            counsellor_id=counsellor_id,
            scheduled_time=scheduled_time,
            session_type=session_type
        )
        student = Student.query.get(student_id)
        counsellor = Counsellor.query.get(counsellor_id)

        EmailService.send_booking_confirmation_to_student(student, counsellor, appointment)
        EmailService.send_booking_notification_to_counsellor(student, counsellor, appointment)
        log_audit(current_user.id, 'admin_book_appointment', 'appointment', appointment.id)
        flash('Appointment booked successfully.', 'success')
        return redirect(url_for('admin.dashboard'))

    students = Student.query.all()
    counsellors = Counsellor.query.filter_by(is_available=True).all()
    return render_template('admin/book_for_student.html', students=students, counsellors=counsellors)


@admin_bp.route('/audit-logs')
@login_required
@role_required('admin')
def view_audit_logs():
    page = request.args.get('page', 1, type=int)
    logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).paginate(
        page=page, per_page=50, error_out=False
    )
    return render_template('admin/audit_logs.html', logs=logs)


@admin_bp.route('/consent-logs')
@login_required
@role_required('admin')
def view_consent_logs():
    logs = ConsentLog.query.order_by(ConsentLog.timestamp.desc()).all()
    return render_template('admin/consent_logs.html', logs=logs)


@admin_bp.route('/api/stats')
@login_required
@role_required('admin')
def get_stats():
    start_date = datetime.utcnow() - timedelta(days=30)

    appointments_by_day = db.session.query(
        db.func.date(Appointment.scheduled_time),
        db.func.count(Appointment.id)
    ).filter(
        Appointment.scheduled_time >= start_date
    ).group_by(db.func.date(Appointment.scheduled_time)).all()

    counsellor_workloads = []
    for c in Counsellor.query.all():
        count = Appointment.query.filter(
            Appointment.counsellor_id == c.id,
            Appointment.scheduled_time >= start_date
        ).count()
        counsellor_workloads.append({
            'name': c.get_full_name(),
            'count': count
        })

    return jsonify({
        'appointments_by_day': [{'date': str(d[0]), 'count': d[1]} for d in appointments_by_day],
        'counsellor_workloads': counsellor_workloads
    })