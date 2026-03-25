# utils/audit.py
from models import db, AuditLog
from flask import request

def log_audit(user_id, action, entity_type=None, entity_id=None, details=None):
    try:
        log = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
            ip_address=request.remote_addr if request else None
        )
        db.session.add(log)
        db.session.commit()
    except:
        db.session.rollback()