import uuid
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

MONGO_NS = uuid.UUID("6ba7b812-9dad-11d1-80b4-00c04fd430c8")


def oid_to_uuid(oid) -> uuid.UUID:
    return uuid.uuid5(MONGO_NS, str(oid))


class Command(BaseCommand):
    help = "Idempotent one-off data migration from MongoDB (school_db) to PostgreSQL."

    def add_arguments(self, parser):
        parser.add_argument(
            "--mongo-uri",
            default="mongodb://localhost:27017/school_db",
            help="MongoDB connection URI (requires pymongo installed).",
        )

    def handle(self, *args, **options):
        try:
            import pymongo
        except ImportError as exc:
            raise CommandError("Install pymongo (`pip install pymongo bcrypt`) before running migrate_from_mongo.") from exc

        from apps.accounts.models import ParentProfile, School, SchoolClass, StudentProfile, TeacherPermission, TeacherProfile, User

        client = pymongo.MongoClient(options["mongo_uri"])
        db = client.get_default_database()

        with transaction.atomic():
            for doc in db["admins"].find():
                sid = oid_to_uuid(doc["_id"])
                school, _ = School.objects.update_or_create(
                    id=sid,
                    defaults={
                        "school_name": doc.get("schoolName", ""),
                        "school_code": doc.get("schoolCode") or f"SCH-{str(sid)[:8]}",
                        "school_address": doc.get("schoolAddress", ""),
                        "school_phone": doc.get("schoolPhone", ""),
                        "school_email": doc.get("schoolEmail", ""),
                        "website": doc.get("website", ""),
                        "logo": doc.get("logo", ""),
                        "is_verified": bool(doc.get("isVerified", True)),
                    },
                )
                raw_hash = doc.get("password", "")
                dj_pass = f"bcrypt${raw_hash}" if raw_hash.startswith("$2") else raw_hash
                User.objects.update_or_create(
                    id=sid,
                    defaults={
                        "username": f"schooladmin:{sid}",
                        "email": (doc.get("email") or "").lower(),
                        "password": dj_pass,
                        "name": doc.get("name", "Admin"),
                        "phone": doc.get("phone", ""),
                        "role": "schooladmin",
                        "school": school,
                        "is_active": bool(doc.get("isActive", True)),
                        "is_verified": bool(doc.get("isVerified", True)),
                    },
                )

            for doc in db["teachers"].find():
                tid = oid_to_uuid(doc["_id"])
                sid = oid_to_uuid(doc["school"])
                raw_hash = doc.get("password", "")
                dj_pass = f"bcrypt${raw_hash}" if raw_hash.startswith("$2") else raw_hash
                u, _ = User.objects.update_or_create(
                    id=tid,
                    defaults={
                        "username": f"teacher:{tid}",
                        "email": (doc.get("email") or "").lower(),
                        "password": dj_pass,
                        "name": doc.get("name", ""),
                        "phone": doc.get("phone", ""),
                        "role": "teacher",
                        "school_id": sid,
                        "is_active": bool(doc.get("isActive", True)),
                        "is_verified": True,
                    },
                )
                tp, _ = TeacherProfile.objects.update_or_create(
                    id=tid,
                    defaults={
                        "user": u,
                        "school_id": sid,
                        "teacher_id": doc.get("teacherId") or f"TCH-{str(tid)[:8]}",
                        "subjects": doc.get("subjects") or [],
                        "classes": doc.get("classes") or [],
                        "qualification": doc.get("qualification", ""),
                        "experience": doc.get("experience", ""),
                        "designation": doc.get("designation", "Teacher"),
                    },
                )
                perms_obj, _ = TeacherPermission.objects.get_or_create(teacher=tp, defaults={"school_id": sid})
                if isinstance(doc.get("permissions"), dict):
                    perms_obj.set_from_dict(doc["permissions"])
                    perms_obj.save()

            for doc in db["classes"].find():
                cid = oid_to_uuid(doc["_id"])
                sid = oid_to_uuid(doc["school"])
                ct_id = oid_to_uuid(doc["classTeacher"]) if doc.get("classTeacher") else None
                SchoolClass.objects.update_or_create(
                    id=cid,
                    defaults={
                        "school_id": sid,
                        "name": doc.get("name", ""),
                        "section": (doc.get("section") or "").upper(),
                        "class_teacher_id": ct_id,
                        "room": doc.get("room", ""),
                        "subjects": doc.get("subjects") or [],
                    },
                )

            for doc in db["parents"].find():
                pid = oid_to_uuid(doc["_id"])
                sid = oid_to_uuid(doc["school"]) if doc.get("school") else None
                raw_hash = doc.get("password", "")
                dj_pass = f"bcrypt${raw_hash}" if raw_hash.startswith("$2") else raw_hash
                u, _ = User.objects.update_or_create(
                    id=pid,
                    defaults={
                        "username": f"parent:{pid}",
                        "email": (doc.get("email") or "").lower(),
                        "password": dj_pass,
                        "name": doc.get("name", ""),
                        "phone": doc.get("phone", ""),
                        "role": "parent",
                        "school_id": sid,
                        "is_active": bool(doc.get("isActive", True)),
                    },
                )
                ParentProfile.objects.update_or_create(
                    id=pid,
                    defaults={
                        "user": u,
                        "school_id": sid,
                        "relation": doc.get("relation", "father"),
                    },
                )

            for doc in db["students"].find():
                stid = oid_to_uuid(doc["_id"])
                sid = oid_to_uuid(doc["school"])
                raw_hash = doc.get("password") or ""
                dj_pass = f"bcrypt${raw_hash}" if raw_hash.startswith("$2") else raw_hash
                u, _ = User.objects.update_or_create(
                    id=stid,
                    defaults={
                        "username": f"student:{stid}",
                        "email": (doc.get("email") or "").lower() or None,
                        "password": dj_pass,
                        "name": doc.get("name", ""),
                        "phone": doc.get("phone", ""),
                        "photo": doc.get("photo", ""),
                        "role": "student",
                        "school_id": sid,
                        "is_active": bool(doc.get("isActive", True)),
                    },
                )
                StudentProfile.objects.update_or_create(
                    id=stid,
                    defaults={
                        "user": u,
                        "school_id": sid,
                        "student_id": doc.get("studentId") or f"STU-{str(stid)[:8]}",
                        "class_name": doc.get("class", ""),
                        "section": doc.get("section", ""),
                        "roll_number": doc.get("rollNumber", ""),
                        "gender": doc.get("gender", "male"),
                        "address": doc.get("address", ""),
                        "blood_group": doc.get("bloodGroup", ""),
                        "class_teacher_id": oid_to_uuid(doc["classTeacher"]) if doc.get("classTeacher") else None,
                        "parent_id": oid_to_uuid(doc["parent"]) if doc.get("parent") else None,
                        "can_use_ai": bool(doc.get("canUseAI", True)),
                        "points": int(doc.get("points") or 0),
                        "streak_days": int(doc.get("streakDays") or 0),
                        "badges": doc.get("badges") or [],
                    },
                )

        self.stdout.write(self.style.SUCCESS("MongoDB accounts, classes, teachers, parents, and students migrated!"))
