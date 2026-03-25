# utils/decorators.py
from functools import wraps
from flask import flash, redirect, url_for
from flask_login import current_user


def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('auth.login'))

            if current_user.role not in roles:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('main.index'))

            return f(*args, **kwargs)

        return decorated_function

    return decorator


def consent_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.role == 'student':
            from models import Student
            student = Student.query.get(current_user.id)
            if not student.has_consent():
                flash('You must provide POPIA consent to access this feature.', 'warning')
                return redirect(url_for('auth.consent'))
        return f(*args, **kwargs)

    return decorated_function