import math


def serialize_exam(exam) -> dict:
    cb = None
    if exam.created_by:
        tid = getattr(getattr(exam.created_by, "teacher_profile", None), "teacher_id", "")
        cb = {"_id": str(exam.created_by_id), "name": exam.created_by.name, "teacherId": tid}
    return {
        "_id": str(exam.id),
        "id": str(exam.id),
        "school": str(exam.school_id),
        "title": exam.title,
        "class": exam.class_name,
        "section": exam.section,
        "subject": exam.subject,
        "date": exam.date.isoformat(),
        "startTime": exam.start_time,
        "endTime": exam.end_time,
        "totalMarks": exam.total_marks,
        "passingMarks": exam.passing_marks,
        "examType": exam.exam_type,
        "createdBy": cb,
        "instructions": exam.instructions,
        "status": exam.status,
        "createdAt": exam.created_at.isoformat() if exam.created_at else None,
    }


def serialize_test(test) -> dict:
    return {
        "_id": str(test.id),
        "id": str(test.id),
        "school": str(test.school_id),
        "title": test.title,
        "classId": {
            "_id": str(test.class_ref.id),
            "id": str(test.class_ref.id),
            "name": test.class_ref.name,
            "section": test.class_ref.section,
        },
        "subjectId": {
            "_id": str(test.subject.id),
            "id": str(test.subject.id),
            "name": test.subject.name,
            "code": test.subject.code,
        },
        "date": test.date.isoformat(),
        "totalMarks": test.total_marks,
        "duration": test.duration,
        "description": test.description,
        "status": test.status,
        "createdAt": test.created_at.isoformat() if test.created_at else None,
    }


def serialize_exam_subject(es) -> dict:
    return {
        "_id": str(es.id),
        "id": str(es.id),
        "school": str(es.school_id),
        "examId": str(es.exam_id),
        "subjectId": {
            "_id": str(es.subject.id),
            "id": str(es.subject.id),
            "name": es.subject.name,
            "code": es.subject.code,
        },
        "date": es.date.isoformat(),
        "totalMarks": es.total_marks,
        "duration": es.duration,
    }


def serialize_scheduled_exam(se, subjects=None) -> dict:
    data = {
        "_id": str(se.id),
        "id": str(se.id),
        "school": str(se.school_id),
        "title": se.title,
        "classId": {
            "_id": str(se.class_ref.id),
            "id": str(se.class_ref.id),
            "name": se.class_ref.name,
            "section": se.class_ref.section,
        },
        "examType": se.exam_type,
        "startDate": se.start_date.isoformat(),
        "endDate": se.end_date.isoformat(),
        "description": se.description,
        "status": se.status,
        "createdAt": se.created_at.isoformat() if se.created_at else None,
    }
    if subjects is not None:
        data["subjects"] = [serialize_exam_subject(es) for es in subjects]
    return data


def serialize_result(r, include_student: bool = False) -> dict:
    student_val = str(r.student.user_id)
    if include_student and r.student:
        student_val = {
            "_id": str(r.student.user_id),
            "id": str(r.student.user_id),
            "name": r.student.user.name,
            "studentId": r.student.student_id,
            "rollNumber": r.student.roll_number,
            "class": r.student.class_name,
            "section": r.student.section,
        }
    return {
        "_id": str(r.id),
        "id": str(r.id),
        "school": str(r.school_id),
        "sourceType": r.source_type,
        "exam": (
            {
                "_id": str(r.exam.id),
                "title": r.exam.title,
                "subject": r.exam.subject,
                "date": r.exam.date.isoformat(),
                "examType": r.exam.exam_type,
                "totalMarks": r.exam.total_marks,
            }
            if r.exam
            else None
        ),
        "testId": (
            {
                "_id": str(r.test.id),
                "title": r.test.title,
                "date": r.test.date.isoformat(),
                "totalMarks": r.test.total_marks,
                "subjectId": {"_id": str(r.test.subject.id), "name": r.test.subject.name, "code": r.test.subject.code},
            }
            if r.test
            else None
        ),
        "scheduledExamId": (
            {
                "_id": str(r.scheduled_exam.id),
                "title": r.scheduled_exam.title,
                "examType": r.scheduled_exam.exam_type,
                "startDate": r.scheduled_exam.start_date.isoformat(),
            }
            if r.scheduled_exam
            else None
        ),
        "examSubjectId": (
            {
                "_id": str(r.exam_subject.id),
                "subjectId": {
                    "_id": str(r.exam_subject.subject.id),
                    "name": r.exam_subject.subject.name,
                    "code": r.exam_subject.subject.code,
                },
            }
            if r.exam_subject
            else None
        ),
        "student": student_val,
        "marksObtained": r.marks_obtained,
        "totalMarks": r.total_marks,
        "grade": r.grade,
        "percentage": r.percentage,
        "isPassed": r.is_passed,
        "remarks": r.remarks,
        "isPublished": r.is_published,
        "publishedAt": r.published_at.isoformat() if r.published_at else None,
        "createdAt": r.created_at.isoformat() if r.created_at else None,
    }


def passing_marks_for(total_marks: int) -> int:
    return math.ceil(total_marks * 0.33)
