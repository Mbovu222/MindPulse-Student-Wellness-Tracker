# models/wellness.py
from . import db
from datetime import datetime


class WellnessLog(db.Model):
    __tablename__ = 'wellness_logs'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)

    # Wellness metrics (all on 1-5 scale except sleep)
    mood = db.Column(db.Integer, nullable=False)  # 1 = Very Low, 5 = Excellent
    stress_level = db.Column(db.Integer, nullable=False)  # 1 = None, 5 = Extreme
    sleep_hours = db.Column(db.Float, nullable=False)  # Actual hours (e.g., 7.5)
    sleep_quality = db.Column(db.Integer, nullable=False)  # 1 = Very Poor, 5 = Excellent
    academic_pressure = db.Column(db.Integer, nullable=False)  # 1 = None, 5 = Overwhelming

    # Optional text
    notes = db.Column(db.Text)

    # Anonymous submission
    is_anonymous = db.Column(db.Boolean, default=False)

    # Timestamp
    logged_at = db.Column(db.DateTime, default=datetime.utcnow)
    log_date = db.Column(db.Date, nullable=False)  # The date this log represents

    # Relationships
    student = db.relationship('Student', back_populates='wellness_logs')

    def get_risk_indicators(self):
        """Return list of risk indicators based on this log"""
        indicators = []

        if self.mood <= 2:
            indicators.append('Low mood')
        if self.stress_level >= 4:
            indicators.append('High stress')
        if self.sleep_hours < 5:
            indicators.append('Severe sleep deprivation')
        elif self.sleep_hours < 6:
            indicators.append('Insufficient sleep')
        if self.sleep_quality <= 2:
            indicators.append('Poor sleep quality')
        if self.academic_pressure >= 4:
            indicators.append('High academic pressure')

        return indicators

    def calculate_wellness_score(self):
        """Calculate overall wellness score (0-100, higher is better)"""
        # Mood: 20 points max
        mood_score = (self.mood / 5) * 20

        # Stress: 20 points max (inverted, lower stress = higher score)
        stress_score = ((6 - self.stress_level) / 5) * 20

        # Sleep hours: 20 points max (optimal 7-9 hours)
        if 7 <= self.sleep_hours <= 9:
            sleep_hours_score = 20
        elif 5 <= self.sleep_hours < 7:
            sleep_hours_score = 15
        elif self.sleep_hours >= 9:
            sleep_hours_score = 15
        elif 4 <= self.sleep_hours < 5:
            sleep_hours_score = 10
        else:
            sleep_hours_score = 5

        # Sleep quality: 20 points max
        sleep_quality_score = (self.sleep_quality / 5) * 20

        # Academic pressure: 20 points max (inverted)
        pressure_score = ((6 - self.academic_pressure) / 5) * 20

        total = mood_score + stress_score + sleep_hours_score + sleep_quality_score + pressure_score
        return round(total, 1)