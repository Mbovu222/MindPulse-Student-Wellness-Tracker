# routes/auth.py
from flask import Blueprint, render_template, redirect, url_for, flash, request, session
from flask_login import login_user, logout_user, login_required, current_user
from models import db, User, Student, Counsellor, Admin
from utils.decorators import role_required
from utils.audit import log_audit
import re
from services.email_service import EmailService

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect_based_on_role(current_user)

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not email or not password:
            flash('Please provide both email and password.', 'danger')
            return render_template('auth/login.html')

        user = User.query.filter_by(email=email, is_active=True).first()

        if user and user.check_password(password):
            login_user(user, remember=request.form.get('remember', False))
            user.last_login = db.func.now()
            db.session.commit()

            log_audit(user.id, 'login', 'user', user.id)

            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            return redirect_based_on_role(user)
        else:
            flash('Invalid email or password.', 'danger')
            if user:
                log_audit(user.id if user else None, 'failed_login', 'user', None, f'Failed login attempt for {email}')

    return render_template('auth/login.html')


def redirect_based_on_role(user):
    if user.role == 'student':
        return redirect(url_for('student.dashboard'))
    elif user.role == 'counsellor':
        return redirect(url_for('counsellor.dashboard'))
    elif user.role == 'admin':
        return redirect(url_for('admin.dashboard'))
    return redirect(url_for('main.index'))


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        student_number = request.form.get('student_number', '').strip()

        errors = []

        if not all([email, password, confirm_password, first_name, last_name, student_number]):
            errors.append('All fields are required.')

        if password != confirm_password:
            errors.append('Passwords do not match.')

        if len(password) < 8:
            errors.append('Password must be at least 8 characters long.')

        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
            errors.append('Please enter a valid email address.')

        if User.query.filter_by(email=email).first():
            errors.append('Email already registered.')

        if Student.query.filter_by(student_number=student_number).first():
            errors.append('Student number already registered.')

        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template('auth/register.html')

        student = Student(
            email=email,
            first_name=first_name,
            last_name=last_name,
            student_number=student_number,
            role='student'
        )
        student.set_password(password)

        db.session.add(student)
        db.session.commit()
        EmailService.send_registration_email(student)
        log_audit(student.id, 'register', 'student', student.id)

        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/register.html')


@auth_bp.route('/logout')
@login_required
def logout():
    log_audit(current_user.id, 'logout', 'user', current_user.id)
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('main.index'))


@auth_bp.route('/consent', methods=['GET', 'POST'])
@login_required
@role_required('student')
def consent():
    from models import ConsentLog
    from flask import request

    student = Student.query.get(current_user.id)

    if request.method == 'POST':
        consent_choice = request.form.get('consent')

        if consent_choice == 'accept':
            student.popia_consent = True
            student.consent_date = db.func.now()
            student.consent_withdrawn = False

            consent_log = ConsentLog(
                student_id=student.id,
                action='granted',
                ip_address=request.remote_addr,
                user_agent=request.user_agent.string[:255] if request.user_agent else None
            )
            db.session.add(consent_log)
            db.session.commit()

            log_audit(student.id, 'consent_granted', 'consent', consent_log.id)
            flash('Thank you for providing consent. You can now access all features.', 'success')
            return redirect(url_for('student.dashboard'))

        elif consent_choice == 'decline':
            student.popia_consent = False
            student.consent_withdrawn = True

            consent_log = ConsentLog(
                student_id=student.id,
                action='declined',
                ip_address=request.remote_addr,
                user_agent=request.user_agent.string[:255] if request.user_agent else None
            )
            db.session.add(consent_log)
            db.session.commit()

            log_audit(student.id, 'consent_declined', 'consent', consent_log.id)
            flash('You have declined consent. Limited features are available.', 'warning')
            return redirect(url_for('student.dashboard'))

    return render_template('auth/consent.html')