# services/risk_service.py
from models import db, RiskFlag, Notification


class RiskService:
    @staticmethod
    def flag_student(student_id, counsellor_id, risk_level, reason):
        flag = RiskFlag(
            student_id=student_id,
            counsellor_id=counsellor_id,
            risk_level=risk_level,
            reason=reason
        )
        db.session.add(flag)
        db.session.commit()

        from services.notification_service import NotificationService
        NotificationService.create_notification(
            user_id=counsellor_id,
            title=f"Risk Flag Created - {risk_level.upper()}",
            message=f"Student flagged with {risk_level} risk level.",
            type='warning' if risk_level in ['medium', 'high'] else 'emergency'
        )

        return flag

    @staticmethod
    def resolve_flag(flag_id, resolved_by):
        flag = RiskFlag.query.get(flag_id)
        if flag:
            flag.is_active = False
            flag.resolved_at = db.func.now()
            flag.resolved_by = resolved_by
            db.session.commit()
        return flag

    @staticmethod
    def get_active_flags_for_counsellor(counsellor_id):
        return RiskFlag.query.filter_by(
            counsellor_id=counsellor_id,
            is_active=True
        ).order_by(RiskFlag.created_at.desc()).all()