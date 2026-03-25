# services/booking_service.py
from models import db, Appointment, Counsellor, Student, Availability
from datetime import datetime, timedelta

from datetime import datetime, timedelta
from models import RecurrenceRule, Appointment, db

class BookingService:
    @staticmethod
    def create_recurring_appointments(rule_id):
        """Create next appointment based on recurrence rule"""
        rule = RecurrenceRule.query.get(rule_id)
        if not rule or not rule.is_active:
            return None

        # Find last appointment for this rule
        last_appointment = Appointment.query.filter_by(
            recurrence_rule_id=rule_id
        ).order_by(Appointment.scheduled_time.desc()).first()

        if last_appointment:
            base_date = last_appointment.scheduled_time.date()
        else:
            base_date = rule.start_date

        # Calculate next date based on frequency
        if rule.frequency == 'weekly':
            next_date = base_date + timedelta(weeks=1)
        elif rule.frequency == 'biweekly':
            next_date = base_date + timedelta(weeks=2)
        elif rule.frequency == 'monthly':
            next_date = base_date + timedelta(weeks=4)
        else:
            next_date = base_date + timedelta(weeks=1)

        # Check if beyond end date
        if rule.end_date and next_date > rule.end_date:
            rule.is_active = False
            db.session.commit()
            return None

        # Create next appointment
        from datetime import datetime
        scheduled_time = datetime.combine(next_date, rule.start_time)

        appointment = Appointment(
            student_id=rule.student_id,
            counsellor_id=rule.counsellor_id,
            scheduled_time=scheduled_time,
            session_type='physical',  # Default, could be stored in rule
            is_recurring=True,
            recurrence_rule_id=rule.id,
            duration_minutes=rule.duration_minutes
        )

        db.session.add(appointment)
        db.session.commit()

        return appointment

    @staticmethod
    def check_and_create_recurring():
        """Check all active rules and create next appointments if needed"""
        rules = RecurrenceRule.query.filter_by(is_active=True).all()
        created = []

        for rule in rules:
            # Check if next appointment is needed (within 7 days)
            last_appointment = Appointment.query.filter_by(
                recurrence_rule_id=rule.id
            ).order_by(Appointment.scheduled_time.desc()).first()

            if not last_appointment:
                # Create first recurring appointment
                appt = BookingService.create_recurring_appointments(rule.id)
                if appt:
                    created.append(appt)
            else:
                # Check if we need to schedule next one
                days_until_next = (last_appointment.scheduled_time.date() - datetime.utcnow().date()).days

                if days_until_next <= 2:  # Create next if within 2 days
                    appt = BookingService.create_recurring_appointments(rule.id)
                    if appt:
                        created.append(appt)

        return created

    @staticmethod
    def create_appointment(student_id, counsellor_id, scheduled_time, session_type, is_initial=False):
        existing = Appointment.query.filter(
            Appointment.counsellor_id == counsellor_id,
            Appointment.scheduled_time == scheduled_time,
            Appointment.status == 'scheduled'
        ).first()

        if existing:
            raise ValueError("Time slot already booked")

        counsellor = Counsellor.query.get(counsellor_id)

        daily_count = Appointment.query.filter(
            Appointment.counsellor_id == counsellor_id,
            db.func.date(Appointment.scheduled_time) == scheduled_time.date(),
            Appointment.status.in_(['scheduled', 'completed'])
        ).count()

        if daily_count >= counsellor.max_daily_appointments:
            raise ValueError("Counsellor has reached daily capacity")

        student_existing_same_day = Appointment.query.filter(
            Appointment.student_id == student_id,
            db.func.date(Appointment.scheduled_time) == scheduled_time.date(),
            Appointment.status.in_(['scheduled', 'completed'])
        ).first()

        if student_existing_same_day:
            raise ValueError("Student can only book one session per day")

        appointment = Appointment(
            student_id=student_id,
            counsellor_id=counsellor_id,
            scheduled_time=scheduled_time,
            session_type=session_type,
            is_initial=is_initial,
            location="Counselling Center Room 101" if session_type == 'physical' else None,
            online_link=counsellor.teams_link if session_type == 'online' else None
        )

        db.session.add(appointment)
        db.session.commit()

        return appointment

    @staticmethod
    def create_emergency_appointment(student_id, counsellor_id, reason):
        next_slot = datetime.utcnow() + timedelta(hours=1)

        appointment = Appointment(
            student_id=student_id,
            counsellor_id=counsellor_id,
            scheduled_time=next_slot,
            session_type='online',
            is_emergency=True,
            is_initial=False,
            online_link=Counsellor.query.get(counsellor_id).teams_link
        )

        db.session.add(appointment)
        db.session.commit()

        return appointment

    @staticmethod
    def cancel_appointment(appointment_id, reason=None):
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            raise ValueError("Appointment not found")

        appointment.status = 'cancelled'
        appointment.cancellation_reason = reason
        db.session.commit()

        return appointment

    @staticmethod
    def reschedule_appointment(appointment_id, new_time):
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            raise ValueError("Appointment not found")

        existing = Appointment.query.filter(
            Appointment.counsellor_id == appointment.counsellor_id,
            Appointment.scheduled_time == new_time,
            Appointment.status == 'scheduled',
            Appointment.id != appointment_id
        ).first()

        if existing:
            raise ValueError("New time slot already booked")

        appointment.scheduled_time = new_time
        appointment.status = 'scheduled'
        db.session.commit()

        return appointment