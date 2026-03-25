# services/email_service.py
import smtplib
from email.message import EmailMessage
from flask import current_app


class EmailService:
    @staticmethod
    def send_email(to_email, subject, body, html_body=None):
        if not current_app.config.get('MAIL_ENABLED', False):
            current_app.logger.info(f"[EMAIL DISABLED] To: {to_email} | Subject: {subject}")
            return False

        server = current_app.config.get('MAIL_SERVER')
        port = current_app.config.get('MAIL_PORT')
        use_tls = current_app.config.get('MAIL_USE_TLS')
        use_ssl = current_app.config.get('MAIL_USE_SSL')
        username = current_app.config.get('MAIL_USERNAME')
        password = current_app.config.get('MAIL_PASSWORD')
        sender = current_app.config.get('MAIL_DEFAULT_SENDER')

        if not all([server, port, username, password, sender]):
            current_app.logger.error("Email config is incomplete.")
            return False

        msg = EmailMessage()
        msg['Subject'] = subject
        msg['From'] = sender
        msg['To'] = to_email
        msg.set_content(body)

        if html_body:
            msg.add_alternative(html_body, subtype='html')

        try:
            if use_ssl:
                with smtplib.SMTP_SSL(server, port) as smtp:
                    smtp.login(username, password)
                    smtp.send_message(msg)
            else:
                with smtplib.SMTP(server, port) as smtp:
                    if use_tls:
                        smtp.starttls()
                    smtp.login(username, password)
                    smtp.send_message(msg)

            return True
        except Exception as e:
            current_app.logger.error(f"Failed to send email to {to_email}: {str(e)}")
            return False

    @staticmethod
    def send_account_created_email(user, temporary_password=None):
        subject = "Your Student Wellness System account has been created"

        body = (
            f"Hello {user.get_full_name()},\n\n"
            f"Your account has been created successfully.\n"
            f"Email: {user.email}\n"
        )

        if temporary_password:
            body += f"Temporary password: {temporary_password}\n"

        body += (
            "\nPlease log in and change your password as soon as possible.\n\n"
            "Student Wellness System"
        )

        return EmailService.send_email(user.email, subject, body)

    @staticmethod
    def send_registration_email(student):
        subject = "Welcome to the Student Wellness System"
        body = (
            f"Hello {student.get_full_name()},\n\n"
            "Your student account has been created successfully.\n"
            "You can now log in and use the system.\n\n"
            "Student Wellness System"
        )
        return EmailService.send_email(student.email, subject, body)

    @staticmethod
    def send_booking_confirmation_to_student(student, counsellor, appointment):
        subject = "Appointment booking confirmed"

        if appointment.session_type == 'online':
            body = (
                f"Hello {student.get_full_name()},\n\n"
                "Your appointment has been booked successfully.\n\n"
                f"Counsellor: {counsellor.get_full_name()}\n"
                f"Date and time: {appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')}\n"
                f"Session type: Microsoft Teams\n\n"
                "This session will be held on Microsoft Teams.\n"
                "Your counsellor will send you the meeting details.\n\n"
                "Student Wellness System"
            )
        else:
            body = (
                f"Hello {student.get_full_name()},\n\n"
                "Your appointment has been booked successfully.\n\n"
                f"Counsellor: {counsellor.get_full_name()}\n"
                f"Date and time: {appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')}\n"
                f"Session type: In-Person\n"
                f"Location: {appointment.location or 'Counselling Centre'}\n\n"
                "Student Wellness System"
            )

        return EmailService.send_email(student.email, subject, body)

    @staticmethod
    def send_booking_notification_to_counsellor(student, counsellor, appointment):
        subject = "New appointment booked"

        if appointment.session_type == 'online':
            body = (
                f"Hello {counsellor.get_full_name()},\n\n"
                "A new appointment has been booked.\n\n"
                f"Student: {student.get_full_name()}\n"
                f"Student Email: {student.email}\n"
                f"Date and time: {appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')}\n"
                f"Session type: Microsoft Teams\n\n"
                "This session will be held on Microsoft Teams.\n"
                "Please email the student the Teams meeting details.\n\n"
                "Student Wellness System"
            )
        else:
            body = (
                f"Hello {counsellor.get_full_name()},\n\n"
                "A new appointment has been booked.\n\n"
                f"Student: {student.get_full_name()}\n"
                f"Student Email: {student.email}\n"
                f"Date and time: {appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')}\n"
                f"Session type: In-Person\n"
                f"Location: {appointment.location or 'Counselling Centre'}\n\n"
                "Student Wellness System"
            )

        return EmailService.send_email(counsellor.email, subject, body)
    @staticmethod
    def send_cancellation_email(student, counsellor, appointment):
        subject = "Appointment cancelled"
        body = (
            f"Hello {student.get_full_name()},\n\n"
            f"Your appointment with {counsellor.get_full_name()} on "
            f"{appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')} has been cancelled.\n\n"
            "Student Wellness System"
        )
        return EmailService.send_email(student.email, subject, body)

    @staticmethod
    def send_cancellation_notice_to_counsellor(student, counsellor, appointment):
        subject = "Appointment cancellation notice"
        body = (
            f"Hello {counsellor.get_full_name()},\n\n"
            f"The appointment with {student.get_full_name()} on "
            f"{appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')} has been cancelled.\n\n"
            "Student Wellness System"
        )
        return EmailService.send_email(counsellor.email, subject, body)

    @staticmethod
    def send_emergency_email(student, counsellor, appointment, reason):
        subject = "Emergency counselling request"
        body = (
            f"Hello {counsellor.get_full_name()},\n\n"
            "An emergency session has been assigned to you.\n\n"
            f"Student: {student.get_full_name()}\n"
            f"Scheduled time: {appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')}\n"
            f"Reason: {reason}\n\n"
            "Student Wellness System"
        )
        return EmailService.send_email(counsellor.email, subject, body)

    @staticmethod
    def send_password_reset_email(user, temporary_password):
        subject = "Your password has been reset"
        body = (
            f"Hello {user.get_full_name()},\n\n"
            "Your password has been reset.\n"
            f"Temporary password: {temporary_password}\n\n"
            "Please log in and change it immediately.\n\n"
            "Student Wellness System"
        )
        return EmailService.send_email(user.email, subject, body)

    @staticmethod
    def send_appointment_reminder(user, appointment, counterpart_name):
        subject = "Appointment reminder"
        body = (
            f"Hello {user.get_full_name()},\n\n"
            "This is a reminder for your upcoming appointment.\n\n"
            f"With: {counterpart_name}\n"
            f"Date and time: {appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')}\n"
            f"Session type: {appointment.session_type}\n"
            f"Location: {appointment.location or 'Online'}\n"
            f"Online link: {appointment.online_link or 'N/A'}\n\n"
            "Student Wellness System"
        )
        return EmailService.send_email(user.email, subject, body)