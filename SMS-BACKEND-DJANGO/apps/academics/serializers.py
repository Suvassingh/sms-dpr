def serialize_subject(subject, include_description: bool = True) -> dict:
    data = {
        "_id": str(subject.id),
        "id": str(subject.id),
        "name": subject.name,
        "code": subject.code,
        "school": str(subject.school_id),
        "createdAt": subject.created_at.isoformat() if subject.created_at else None,
        "updatedAt": subject.updated_at.isoformat() if subject.updated_at else None,
    }
    if include_description:
        data["description"] = subject.description
    return data


def serialize_period(period) -> dict:
    return {
        "_id": str(period.id),
        "id": str(period.id),
        "school": str(period.school_id),
        "label": period.label,
        "startTime": period.start_time,
        "endTime": period.end_time,
        "isBreak": period.is_break,
        "periodNumber": period.period_number,
        "order": period.order,
        "createdAt": period.created_at.isoformat() if period.created_at else None,
        "updatedAt": period.updated_at.isoformat() if period.updated_at else None,
    }


def serialize_timetable_entry(entry, populate_teacher: bool = False, populate_class: bool = False) -> dict:
    teacher_val = None
    if entry.teacher_id:
        if populate_teacher and entry.teacher:
            teacher_val = {
                "_id": str(entry.teacher.user_id),
                "id": str(entry.teacher.user_id),
                "name": entry.teacher.user.name,
            }
        else:
            teacher_val = str(entry.teacher.user_id)

    if populate_class and entry.class_ref:
        class_val = {
            "_id": str(entry.class_ref.id),
            "id": str(entry.class_ref.id),
            "name": entry.class_ref.name,
            "section": entry.class_ref.section,
        }
    else:
        class_val = str(entry.class_ref_id)

    return {
        "_id": str(entry.id),
        "id": str(entry.id),
        "school": str(entry.school_id),
        "classId": class_val,
        "teacherId": teacher_val,
        "day": entry.day,
        "periodNumber": entry.period_number,
        "subject": entry.subject,
        "startTime": entry.start_time,
        "endTime": entry.end_time,
        "createdAt": entry.created_at.isoformat() if entry.created_at else None,
        "updatedAt": entry.updated_at.isoformat() if entry.updated_at else None,
    }
