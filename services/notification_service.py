from datetime import datetime, timedelta
from models import db, Notification, Appointment, Counsellor, Student
from services.email_service import EmailService


class NotificationService:
    @staticmethod
    def check_follow_up_reminders():
        """Check for students needing follow-up and notify counsellors"""
        week_ago = datetime.utcnow() - timedelta(days=7)
        six_days_ago = datetime.utcnow() - timedelta(days=6)

        old_appointments = Appointment.query.filter(
            Appointment.status == 'completed',
            Appointment.scheduled_time >= week_ago,
            Appointment.scheduled_time <= six_days_ago,
            Appointment.is_recurring == False
        ).all()

        notifications_sent = []

        for appt in old_appointments:
            has_upcoming = Appointment.query.filter(
                Appointment.student_id == appt.student_id,
                Appointment.counsellor_id == appt.counsellor_id,
                Appointment.scheduled_time > datetime.utcnow(),
                Appointment.status == 'scheduled'
            ).first()

            if not has_upcoming:
                notif = NotificationService.create_notification(
                    user_id=appt.counsellor_id,
                    title="Follow-up Reminder",
                    message=f"Student {appt.student.get_full_name()} hasn't booked a follow-up. Last session was {appt.scheduled_time.strftime('%Y-%m-%d')}.",
                    type='warning'
                )
                notifications_sent.append(notif)

        return notifications_sent

    @staticmethod
    def get_user_notifications(user_id, unread_only=False):
        query = Notification.query.filter_by(user_id=user_id)
        if unread_only:
            query = query.filter_by(is_read=False)
        return query.order_by(Notification.created_at.desc()).all()

    @staticmethod
    def mark_notification_read(notification_id):
        notif = Notification.query.get(notification_id)
        if notif:
            notif.is_read = True
            notif.read_at = datetime.utcnow()
            db.session.commit()
        return notif

    @staticmethod
    def create_notification(user_id, title, message, type='info'):
        notification = Notification(
            user_id=user_id,
            title=title,
            message=message,
            type=type
        )
        db.session.add(notification)
        db.session.commit()
        return notification

    @staticmethod
    def send_upcoming_appointment_reminders():
        """
        Send one reminder per user per appointment once the appointment falls within
        the next 24 hours. Uses Notification records as a marker to avoid duplicates.
        """
        now = datetime.utcnow()
        next_24h = now + timedelta(hours=24)

        upcoming_appointments = Appointment.query.filter(
            Appointment.status == 'scheduled',
            Appointment.scheduled_time > now,
            Appointment.scheduled_time <= next_24h
        ).all()

        sent = []

        for appt in upcoming_appointments:
            student = Student.query.get(appt.student_id)
            counsellor = Counsellor.query.get(appt.counsellor_id)

            if not student or not counsellor:
                continue

            student_marker = f"REMINDER_APPT_{appt.id}_USER_{student.id}"
            counsellor_marker = f"REMINDER_APPT_{appt.id}_USER_{counsellor.id}"

            student_already_sent = Notification.query.filter_by(
                user_id=student.id,
                title="Appointment Reminder",
                message=student_marker
            ).first()

            counsellor_already_sent = Notification.query.filter_by(
                user_id=counsellor.id,
                title="Appointment Reminder",
                message=counsellor_marker
            ).first()

            if not student_already_sent:
                EmailService.send_appointment_reminder(
                    student,
                    appt,
                    counsellor.get_full_name()
                )
                NotificationService.create_notification(
                    user_id=student.id,
                    title="Appointment Reminder",
                    message=student_marker,
                    type='info'
                )

            if not counsellor_already_sent:
                EmailService.send_appointment_reminder(
                    counsellor,
                    appt,
                    student.get_full_name()
                )
                NotificationService.create_notification(
                    user_id=counsellor.id,
                    title="Appointment Reminder",
                    message=counsellor_marker,
                    type='info'
                )

            if not student_already_sent or not counsellor_already_sent:
                sent.append(appt.id)

        return sent

    @staticmethod
    def notify_counsellor_new_booking(counsellor_id, appointment):
        return NotificationService.create_notification(
            user_id=counsellor_id,
            title="New Appointment Booking",
            message=f"New appointment scheduled for {appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')}",
            type='info'
        )

    @staticmethod
    def notify_counsellor_cancellation(counsellor_id, appointment):
        return NotificationService.create_notification(
            user_id=counsellor_id,
            title="Appointment Cancelled",
            message=f"Appointment on {appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')} has been cancelled.",
            type='warning'
        )

    @staticmethod
    def notify_emergency(counsellor_id, student_id, reason):
        student = Student.query.get(student_id)
        return NotificationService.create_notification(
            user_id=counsellor_id,
            title="🚨 EMERGENCY SESSION REQUEST",
            message=f"Emergency request from {student.get_full_name()}. Reason: {reason[:100]}...",
            type='emergency'
        )

    @staticmethod
    def notify_follow_up_reminder(counsellor_id, student_id):
        student = Student.query.get(student_id)
        return NotificationService.create_notification(
            user_id=counsellor_id,
            title="Follow-up Reminder",
            message=f"Time to schedule follow-up with {student.get_full_name()}",
            type='info'
        )