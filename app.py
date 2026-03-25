import os
from dotenv import load_dotenv

# Load .env FIRST
load_dotenv()

from flask import Flask
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from config import config
from models import db, User, Student, Counsellor, Admin
from routes.auth import auth_bp
from routes.student import student_bp
from routes.counsellor import counsellor_bp
from routes.admin import admin_bp
from routes.main import main_bp
from routes.wellness import wellness_bp

login_manager = LoginManager()
csrf = CSRFProtect()


def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'info'

    @login_manager.user_loader
    def load_user(user_id):
        user = User.query.get(int(user_id))
        if user:
            if user.role == 'student':
                return Student.query.get(int(user_id))
            elif user.role == 'counsellor':
                return Counsellor.query.get(int(user_id))
            elif user.role == 'admin':
                return Admin.query.get(int(user_id))
        return None

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(counsellor_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(wellness_bp)

    with app.app_context():
        db.create_all()

    return app


app = create_app(os.getenv('FLASK_ENV', 'default'))
from flask import redirect, url_for, render_template
from flask_login import login_required, current_user
from models import Notification
from datetime import datetime


@app.route('/notifications')
@login_required
def notifications_page():
    notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).all()

    return render_template('notifications.html', notifications=notifications)


@app.route('/notifications/read/<int:notification_id>', methods=['POST'])
@login_required
def mark_notification_read_page(notification_id):
    notification = Notification.query.get_or_404(notification_id)

    if notification.user_id != current_user.id:
        return redirect(url_for('notifications_page'))

    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.session.commit()

    return redirect(url_for('notifications_page'))

@app.route('/check-reminders')
def check_reminders():
    from services.notification_service import NotificationService
    from services.booking_service import BookingService

    recurring_created = BookingService.check_and_create_recurring()
    follow_ups = NotificationService.check_follow_up_reminders()
    appointment_reminders = NotificationService.send_upcoming_appointment_reminders()

    return {
        'recurring_appointments_created': len(recurring_created),
        'follow_up_reminders_sent': len(follow_ups),
        'appointment_reminders_sent': len(appointment_reminders)
    }


@app.route('/routes')
def routes():
    return '<br>'.join(
        f'{rule} → {rule.endpoint}'
        for rule in app.url_map.iter_rules()
    )
@app.route('/mail-debug')
def mail_debug():
    return {
        "MAIL_ENABLED": app.config.get("MAIL_ENABLED"),
        "MAIL_SERVER": app.config.get("MAIL_SERVER"),
        "MAIL_PORT": app.config.get("MAIL_PORT"),
        "MAIL_USE_TLS": app.config.get("MAIL_USE_TLS"),
        "MAIL_USERNAME": app.config.get("MAIL_USERNAME"),
        "MAIL_DEFAULT_SENDER": app.config.get("MAIL_DEFAULT_SENDER"),
        "MAIL_PASSWORD_SET": bool(app.config.get("MAIL_PASSWORD")),
    }


print("MAIN_BP LOADED FROM:", main_bp.import_name)
print("REGISTERED ROUTES:")
print(app.url_map)


if __name__ == '__main__':
    app.run(debug=True, use_reloader=False)