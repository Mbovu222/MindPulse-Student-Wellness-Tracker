# models/risk.py
from . import db
from datetime import datetime


class RiskFlag(db.Model):
    __tablename__ = 'risk_flags'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    counsellor_id = db.Column(db.Integer, db.ForeignKey('counsellors.id'), nullable=False)
    risk_level = db.Column(db.String(20), nullable=False)  # low, medium, high, critical
    reason = db.Column(db.Text, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)
    resolved_by = db.Column(db.Integer, db.ForeignKey('counsellors.id'))

    student = db.relationship('Student', back_populates='risk_flags')
    flagged_by = db.relationship('Counsellor', foreign_keys=[counsellor_id])