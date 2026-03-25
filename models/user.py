from . import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # student, counsellor, admin
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)

    notifications = db.relationship('Notification', back_populates='user', lazy='dynamic')

    __mapper_args__ = {
        'polymorphic_identity': 'user',
        'polymorphic_on': role
    }

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"


class Student(User):
    __tablename__ = 'students'

    id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)
    student_number = db.Column(db.String(20), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    gender_preference = db.Column(db.String(10))  # male, female, no_preference
    primary_counsellor_id = db.Column(db.Integer, db.ForeignKey('counsellors.id'))
    popia_consent = db.Column(db.Boolean, default=False)
    consent_date = db.Column(db.DateTime)
    consent_withdrawn = db.Column(db.Boolean, default=False)
    is_emergency = db.Column(db.Boolean, default=False)

    wellness_logs = db.relationship(
        'WellnessLog',
        back_populates='student',
        lazy='dynamic',
        order_by='WellnessLog.log_date.desc()'
    )
    primary_counsellor = db.relationship(
        'Counsellor',
        foreign_keys=[primary_counsellor_id],
        back_populates='assigned_students'
    )
    appointments = db.relationship('Appointment', back_populates='student', lazy='dynamic')
    ratings = db.relationship('Rating', back_populates='student', lazy='dynamic')
    risk_flags = db.relationship('RiskFlag', back_populates='student', lazy='dynamic')

    __mapper_args__ = {
        'polymorphic_identity': 'student',
    }

    def has_consent(self):
        return self.popia_consent and not self.consent_withdrawn

    def get_latest_wellness_log(self):
        """Get most recent wellness log"""
        return self.wellness_logs.first()

    def get_wellness_trend(self, days=7):
        """Get wellness logs for last N days"""
        from datetime import datetime, timedelta
        from .wellness import WellnessLog

        since = datetime.utcnow() - timedelta(days=days)
        return self.wellness_logs.filter(WellnessLog.log_date >= since.date()).all()

    def get_average_wellness_score(self, days=7):
        """Calculate average wellness score over period"""
        logs = self.get_wellness_trend(days)
        if not logs:
            return None
        scores = [log.calculate_wellness_score() for log in logs]
        return round(sum(scores) / len(scores), 1)


class Counsellor(User):
    __tablename__ = 'counsellors'

    id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)
    employee_number = db.Column(db.String(20), unique=True, nullable=False)
    gender = db.Column(db.String(10))
    specialization = db.Column(db.String(100))
    max_daily_appointments = db.Column(db.Integer, default=8)
    max_weekly_appointments = db.Column(db.Integer, default=30)
    is_available = db.Column(db.Boolean, default=True)
    teams_link = db.Column(db.String(255))

    assigned_students = db.relationship(
        'Student',
        foreign_keys='Student.primary_counsellor_id',
        back_populates='primary_counsellor'
    )
    appointments = db.relationship('Appointment', back_populates='counsellor', lazy='dynamic')
    availabilities = db.relationship('Availability', back_populates='counsellor', lazy='dynamic')
    ratings = db.relationship('Rating', back_populates='counsellor', lazy='dynamic')

    __mapper_args__ = {
        'polymorphic_identity': 'counsellor',
    }

    def get_current_workload(self):
        from datetime import datetime
        from .appointment import Appointment

        today = datetime.utcnow().date()
        return self.appointments.filter(
            db.func.date(Appointment.scheduled_time) == today,
            Appointment.status.in_(['scheduled', 'completed'])
        ).count()


class Admin(User):
    __tablename__ = 'admins'

    id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)
    employee_number = db.Column(db.String(20), unique=True, nullable=False)
    can_reset_passwords = db.Column(db.Boolean, default=True)
    can_manage_users = db.Column(db.Boolean, default=True)

    __mapper_args__ = {
        'polymorphic_identity': 'admin',
    }