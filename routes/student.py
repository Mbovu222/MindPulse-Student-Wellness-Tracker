# routes/student.py
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from models import db, Student, Counsellor, Appointment, Availability, Rating, ConsentLog
from utils.decorators import role_required, consent_required
from utils.audit import log_audit
from services.booking_service import BookingService
from services.notification_service import NotificationService
from datetime import datetime, timedelta
from services.assignment_service import AssignmentService
from flask import current_app
from services.email_service import EmailService
student_bp = Blueprint('student', __name__, url_prefix='/student')


@student_bp.route('/dashboard')
@login_required
@role_required('student')
def dashboard():
    student = Student.query.get(current_user.id)

    auto_assign_enabled = current_app.config.get('AUTO_ASSIGN_COUNSELLOR', True)

    if auto_assign_enabled and not student.primary_counsellor_id and student.has_consent():
        has_appointments = Appointment.query.filter_by(student_id=student.id).first()

        if not has_appointments:
            assigned = AssignmentService.auto_assign_counsellor(
                student.id,
                student.gender_preference
            )
            if assigned:
                flash(f'You have been assigned to {assigned.get_full_name()} as your primary counsellor.', 'info')
                student = Student.query.get(current_user.id)

    scheduled_appointments = Appointment.query.filter(
        Appointment.student_id == student.id,
        Appointment.scheduled_time >= datetime.utcnow(),
        Appointment.status == 'scheduled'
    ).order_by(Appointment.scheduled_time).all()

    rated_appointment_ids = db.session.query(Rating.appointment_id).filter(
        Rating.student_id == student.id
    )

    unrated_completed_appointments = Appointment.query.filter(
        Appointment.student_id == student.id,
        Appointment.status == 'completed',
        ~Appointment.id.in_(rated_appointment_ids)
    ).order_by(Appointment.scheduled_time.desc()).all()

    appointments = scheduled_appointments + unrated_completed_appointments

    primary_counsellor = student.primary_counsellor

    return render_template(
        'student/dashboard.html',
        student=student,
        upcoming_appointments=appointments,
        primary_counsellor=primary_counsellor
    )
@student_bp.route('/counsellors')
@login_required
@role_required('student')
def list_counsellors():
    student = Student.query.get(current_user.id)

    query = Counsellor.query.filter_by(is_available=True, is_active=True)

    if student.gender_preference and student.gender_preference != 'no_preference':
        query = query.filter_by(gender=student.gender_preference)

    all_counsellors = query.all()

    available_counsellors = []
    full_counsellors = []

    for c in all_counsellors:
        c.current_load = c.get_current_workload()
        c.is_full = c.current_load >= c.max_daily_appointments

        if c.is_full:
            full_counsellors.append(c)
        else:
            available_counsellors.append(c)

    return render_template(
        'student/counsellors.html',
        counsellors=available_counsellors,
        full_counsellors=full_counsellors
    )

@student_bp.route('/book/<int:counsellor_id>', methods=['GET', 'POST'])
@login_required
@role_required('student')
def book_appointment(counsellor_id):
    from services.assignment_service import AssignmentService

    student = Student.query.get(current_user.id)
    counsellor = Counsellor.query.get_or_404(counsellor_id)

    # Double-check capacity (in case they accessed direct URL)
    if counsellor.get_current_workload() >= counsellor.max_daily_appointments:
        flash('This counsellor is fully booked for today. Please select another counsellor.', 'danger')
        return redirect(url_for('student.list_counsellors'))

    if not student.has_consent():
        flash('You must provide POPIA consent before booking appointments.', 'warning')
        return redirect(url_for('auth.consent'))

    if request.method == 'POST':
        date_str = request.form.get('date')
        time_str = request.form.get('time')
        session_type = request.form.get('session_type')

        try:
            scheduled_time = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")

            if scheduled_time < datetime.utcnow():
                flash('Cannot book appointments in the past.', 'danger')
                return redirect(request.url)

            # Check capacity again at booking time
            if counsellor.get_current_workload() >= counsellor.max_daily_appointments:
                flash('Sorry, this counsellor just became fully booked. Please select another time or counsellor.',
                      'danger')
                return redirect(url_for('student.list_counsellors'))

            is_initial = student.primary_counsellor_id is None

            appointment = BookingService.create_appointment(
                student_id=student.id,
                counsellor_id=counsellor.id,
                scheduled_time=scheduled_time,
                session_type=session_type,
                is_initial=is_initial
            )

            if is_initial:
                AssignmentService.assign_primary_counsellor(student.id, counsellor.id)

            NotificationService.notify_counsellor_new_booking(counsellor.id, appointment)

            EmailService.send_booking_confirmation_to_student(student, counsellor, appointment)
            EmailService.send_booking_notification_to_counsellor(student, counsellor, appointment)
            log_audit(student.id, 'book_appointment', 'appointment', appointment.id)
            flash('Appointment booked successfully!', 'success')
            return redirect(url_for('student.dashboard'))

        except Exception as e:
            flash(f'Error booking appointment: {str(e)}', 'danger')

    availabilities = Availability.query.filter_by(
        counsellor_id=counsellor.id,
        is_available=True
    ).all()

    # Check if counsellor is available today
    is_today_full = counsellor.get_current_workload() >= counsellor.max_daily_appointments

    return render_template('student/book.html',
                           counsellor=counsellor,
                           availabilities=availabilities,
                           is_today_full=is_today_full)


@student_bp.route('/cancel/<int:appointment_id>', methods=['POST'])
@login_required
@role_required('student')
def cancel_appointment(appointment_id):
    student = Student.query.get(current_user.id)
    appointment = Appointment.query.get_or_404(appointment_id)

    if appointment.student_id != student.id:
        flash('Unauthorized action.', 'danger')
        return redirect(url_for('student.dashboard'))

    if appointment.status != 'scheduled':
        flash('Appointment cannot be cancelled.', 'danger')
        return redirect(url_for('student.dashboard'))

    hours_until = (appointment.scheduled_time - datetime.utcnow()).total_seconds() / 3600

    if hours_until < 24:
        flash('Appointments must be cancelled at least 24 hours in advance.', 'warning')
        return redirect(url_for('student.dashboard'))

    reason = request.form.get('reason', '')

    try:
        BookingService.cancel_appointment(appointment.id, reason)
        NotificationService.notify_counsellor_cancellation(appointment.counsellor_id, appointment)
        student = Student.query.get(appointment.student_id)
        counsellor = Counsellor.query.get(appointment.counsellor_id)

        EmailService.send_cancellation_email(student, counsellor, appointment)
        EmailService.send_cancellation_notice_to_counsellor(student, counsellor, appointment)
        log_audit(student.id, 'cancel_appointment', 'appointment', appointment.id, reason)
        flash('Appointment cancelled successfully.', 'success')
    except Exception as e:
        flash(f'Error cancelling appointment: {str(e)}', 'danger')

    return redirect(url_for('student.dashboard'))


@student_bp.route('/emergency', methods=['GET', 'POST'])
@login_required
@role_required('student')
def emergency_request():
    student = Student.query.get(current_user.id)

    if request.method == 'POST':
        reason = request.form.get('reason', '').strip()

        if not reason:
            flash('Please provide a reason for the emergency request.', 'danger')
            return redirect(request.url)

        student.is_emergency = True

        available_counsellor = (
            db.session.query(Counsellor)
            .outerjoin(
                Appointment,
                db.and_(
                    Appointment.counsellor_id == Counsellor.id,
                    Appointment.scheduled_time >= datetime.utcnow(),
                    Appointment.status == 'scheduled'
                )
            )
            .filter(
                Counsellor.is_available == True,
                Counsellor.is_active == True
            )
            .group_by(Counsellor.id)
            .order_by(db.func.count(Appointment.id).asc())
            .first()

        )
        EmailService.send_emergency_email(student, available_counsellor, appointment, reason)
        EmailService.send_booking_confirmation_to_student(student, available_counsellor, appointment)

        if available_counsellor:
            appointment = BookingService.create_emergency_appointment(
                student_id=student.id,
                counsellor_id=available_counsellor.id,
                reason=reason
            )

            NotificationService.notify_emergency(available_counsellor.id, student.id, reason)
            log_audit(student.id, 'emergency_request', 'appointment', appointment.id)

            flash('Emergency request submitted. A counsellor will contact you shortly.', 'danger')
            return redirect(url_for('student.dashboard'))
        else:
            flash('No counsellors currently available. Please contact the crisis line: 0800-XXX-XXXX', 'danger')

    return render_template('student/emergency.html')


@student_bp.route('/request-change', methods=['POST'])
@login_required
@role_required('student')
def request_counsellor_change():
    student = Student.query.get(current_user.id)
    reason = request.form.get('reason', '').strip()

    if not student.primary_counsellor_id:
        flash('You do not have an assigned counsellor.', 'warning')
        return redirect(url_for('student.dashboard'))

    from models import Counsellor
    from services.notification_service import NotificationService

    # Notify current counsellor
    NotificationService.create_notification(
        user_id=student.primary_counsellor_id,
        title="Counsellor Change Request",
        message=f"{student.get_full_name()} requested a change. Reason: {reason or 'No reason provided'}",
        type='warning'
    )

    # DO NOT remove counsellor immediately
    # student.primary_counsellor_id = None   ❌ remove this line

    log_audit(student.id, 'counsellor_change_request', 'student', student.id, reason)
    flash('Your request has been submitted. An admin will review it.', 'info')

    return redirect(url_for('student.dashboard'))


@student_bp.route('/rate/<int:appointment_id>', methods=['POST'])
@login_required
@role_required('student')
def rate_counsellor(appointment_id):
    student = Student.query.get(current_user.id)
    appointment = Appointment.query.get_or_404(appointment_id)

    if appointment.student_id != student.id or appointment.status != 'completed':
        flash('Invalid rating request.', 'danger')
        return redirect(url_for('student.dashboard'))

    rating_value = request.form.get('rating', type=int)
    feedback = request.form.get('feedback', '').strip()
    is_anonymous = request.form.get('anonymous') == 'on'

    if not rating_value or rating_value < 1 or rating_value > 5:
        flash('Please provide a valid rating between 1 and 5.', 'danger')
        return redirect(url_for('student.dashboard'))

    rating = Rating(
        student_id=student.id if not is_anonymous else None,
        counsellor_id=appointment.counsellor_id,
        appointment_id=appointment.id,
        rating=rating_value,
        feedback=feedback,
        is_anonymous=is_anonymous
    )

    db.session.add(rating)
    db.session.commit()

    log_audit(student.id, 'rate_counsellor', 'rating', rating.id)
    flash('Thank you for your feedback!', 'success')

    return redirect(url_for('student.dashboard'))


@student_bp.route('/api/availability/<int:counsellor_id>')
@login_required
@role_required('student')
def get_availability(counsellor_id):
    date_str = request.args.get('date')
    if not date_str:
        return jsonify({'error': 'Date required'}), 400

    try:
        date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'error': 'Invalid date format'}), 400

    day_of_week = date.weekday()

    availabilities = Availability.query.filter_by(
        counsellor_id=counsellor_id,
        day_of_week=day_of_week,
        is_available=True
    ).all()

    existing_appointments = Appointment.query.filter(
        Appointment.counsellor_id == counsellor_id,
        db.func.date(Appointment.scheduled_time) == date,
        Appointment.status == 'scheduled'
    ).all()

    booked_times = [a.scheduled_time.strftime('%H:%M') for a in existing_appointments]

    slots = []
    for avail in availabilities:
        current = datetime.combine(date, avail.start_time)
        end = datetime.combine(date, avail.end_time)

        while current < end:
            time_str = current.strftime('%H:%M')
            if time_str not in booked_times:
                slots.append(time_str)
            current += timedelta(minutes=30)

    return jsonify({'slots': slots})