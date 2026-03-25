# routes/wellness.py
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from models import db, Student, Counsellor, WellnessLog, Notification
from utils.decorators import role_required, consent_required
from utils.audit import log_audit
from datetime import datetime, timedelta
from models import RiskFlag
wellness_bp = Blueprint('wellness', __name__, url_prefix='/wellness')


@wellness_bp.route('/log', methods=['GET', 'POST'])
@login_required
@role_required('student')
@consent_required
def log_wellness():
    student = Student.query.get(current_user.id)

    # Check if already logged today
    today = datetime.utcnow().date()
    existing_today = WellnessLog.query.filter_by(
        student_id=student.id,
        log_date=today
    ).first()

    if request.method == 'POST':
        if existing_today:
            flash('You have already logged your wellness for today.', 'warning')
            return redirect(url_for('wellness.view_history'))

        try:
            mood = int(request.form.get('mood'))
            stress_level = int(request.form.get('stress_level'))
            sleep_hours = float(request.form.get('sleep_hours'))
            sleep_quality = int(request.form.get('sleep_quality'))
            academic_pressure = int(request.form.get('academic_pressure'))
            notes = request.form.get('notes', '').strip()
            is_anonymous = request.form.get('is_anonymous') == 'on'

            # Validate ranges
            if not all(1 <= x <= 5 for x in [mood, stress_level, sleep_quality, academic_pressure]):
                raise ValueError("Ratings must be between 1 and 5")

            if not 0 <= sleep_hours <= 24:
                raise ValueError("Sleep hours must be between 0 and 24")

            log = WellnessLog(
                student_id=student.id,
                mood=mood,
                stress_level=stress_level,
                sleep_hours=sleep_hours,
                sleep_quality=sleep_quality,
                academic_pressure=academic_pressure,
                notes=notes,
                is_anonymous=is_anonymous,
                log_date=today
            )

            db.session.add(log)
            db.session.commit()

            # Check for risk indicators
            indicators = log.get_risk_indicators()

            if indicators and not is_anonymous:
                from models import RiskFlag

                # Create risk flag
                risk_flag = RiskFlag(
                    student_id=student.id,
                    risk_level='high' if len(indicators) >= 2 else 'medium',
                    reason=', '.join(indicators)
                )
                db.session.add(risk_flag)

                # Notify counsellor
                if student.primary_counsellor_id:
                    from services.notification_service import NotificationService

                    NotificationService.create_notification(
                        user_id=student.primary_counsellor_id,
                        title="⚠️ Student Risk Alert",
                        message=f"{student.get_full_name()} shows risk indicators: {', '.join(indicators)}",
                        type='warning'
                    )

            log_audit(student.id, 'wellness_log', 'wellness_log', log.id)
            flash('Wellness log saved successfully.', 'success')
            return redirect(url_for('wellness.view_history'))

        except ValueError as e:
            flash(f'Invalid input: {str(e)}', 'danger')
        except Exception as e:
            flash(f'Error saving log: {str(e)}', 'danger')

    return render_template('wellness/log.html', existing_today=existing_today)


@wellness_bp.route('/history')
@login_required
@role_required('student')
def view_history():
    student = Student.query.get(current_user.id)
    logs = student.wellness_logs.limit(30).all()  # Last 30 entries

    # Calculate stats
    avg_score = student.get_average_wellness_score(7)
    latest = student.get_latest_wellness_log()

    return render_template('wellness/history.html',
                           logs=logs,
                           avg_score=avg_score,
                           latest=latest)


@wellness_bp.route('/student/<int:student_id>')
@login_required
@role_required('counsellor')
def view_student_wellness(student_id):
    """Counsellor view of student wellness history"""
    counsellor = Counsellor.query.get(current_user.id)
    student = Student.query.get_or_404(student_id)

    # Check if this is their assigned student
    if student.primary_counsellor_id != counsellor.id:
        flash('You can only view wellness data for your assigned students.', 'danger')
        return redirect(url_for('counsellor.dashboard'))

    logs = student.wellness_logs.limit(30).all()
    avg_score = student.get_average_wellness_score(7)
    latest = student.get_latest_wellness_log()

    # Get trend data for chart
    trend_data = []
    for log in reversed(logs[-7:]):  # Last 7 days
        trend_data.append({
            'date': log.log_date.strftime('%Y-%m-%d'),
            'score': log.calculate_wellness_score(),
            'mood': log.mood
        })

    return render_template('wellness/counsellor_view.html',
                           student=student,
                           logs=logs,
                           avg_score=avg_score,
                           latest=latest,
                           trend_data=trend_data)


@wellness_bp.route('/api/trend')
@login_required
@role_required('student')
def api_wellness_trend():
    """API endpoint for wellness trend data (for charts)"""
    student = Student.query.get(current_user.id)
    days = request.args.get('days', 7, type=int)

    logs = student.wellness_logs.filter(
        WellnessLog.log_date >= (datetime.utcnow() - timedelta(days=days)).date()
    ).order_by(WellnessLog.log_date.asc()).all()

    data = {
        'dates': [log.log_date.strftime('%Y-%m-%d') for log in logs],
        'scores': [log.calculate_wellness_score() for log in logs],
        'moods': [log.mood for log in logs],
        'stress': [log.stress_level for log in logs],
        'sleep_hours': [log.sleep_hours for log in logs]
    }

    return jsonify(data)