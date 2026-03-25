from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user
from models import db, Notification
from datetime import datetime

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    return render_template('index.html')


@main_bp.route('/notifications')
@login_required
def notifications():
    notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).all()

    return render_template('notifications.html', notifications=notifications)


@main_bp.route('/notifications/read/<int:notification_id>', methods=['POST'])
@login_required
def mark_notification_read(notification_id):
    notification = Notification.query.get_or_404(notification_id)

    if notification.user_id != current_user.id:
        return redirect(url_for('main.notifications'))

    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.session.commit()

    return redirect(url_for('main.notifications'))