# models/__init__.py
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from .user import User, Student, Counsellor, Admin
from .appointment import Appointment, Availability, RecurrenceRule
from .consent import ConsentLog
from .rating import Rating
from .risk import RiskFlag
from .notification import Notification
from .audit import AuditLog
from .wellness import WellnessLog  # Add this line

__all__ = [
    'db', 'User', 'Student', 'Counsellor', 'Admin',
    'Appointment', 'Availability', 'RecurrenceRule',
    'ConsentLog', 'Rating', 'RiskFlag', 'Notification', 'AuditLog',
    'WellnessLog'  # Add this
]