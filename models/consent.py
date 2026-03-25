# models/consent.py
from . import db
from datetime import datetime


class ConsentLog(db.Model):
    __tablename__ = 'consent_logs'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    action = db.Column(db.String(20), nullable=False)  # granted, withdrawn, declined
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(255))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    popia_version = db.Column(db.String(10), default='1.0')

    student = db.relationship('Student')