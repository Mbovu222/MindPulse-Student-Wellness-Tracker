# services/assignment_service.py
from models import db, Student, Counsellor


class AssignmentService:
    @staticmethod
    def assign_primary_counsellor(student_id, counsellor_id):
        student = Student.query.get(student_id)
        if not student:
            raise ValueError("Student not found")

        student.primary_counsellor_id = counsellor_id
        db.session.commit()
        return student

    @staticmethod
    def auto_assign_counsellor(student_id, gender_preference=None):
        student = Student.query.get(student_id)

        query = Counsellor.query.filter_by(is_available=True)

        if gender_preference and gender_preference != 'no_preference':
            query = query.filter_by(gender=gender_preference)

        available_counsellors = query.all()

        if not available_counsellors:
            return None

        least_loaded = min(available_counsellors,
                           key=lambda c: c.appointments.filter_by(status='scheduled').count())

        student.primary_counsellor_id = least_loaded.id
        db.session.commit()

        return least_loaded

    @staticmethod
    def request_counsellor_change(student_id, reason=None):
        student = Student.query.get(student_id)
        old_counsellor_id = student.primary_counsellor_id
        student.primary_counsellor_id = None
        db.session.commit()
        return old_counsellor_id