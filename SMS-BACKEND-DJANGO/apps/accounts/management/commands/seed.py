import random
from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.academics.models import SchoolPeriod, Subject, TimetableEntry
from apps.accounts.models import (
    AcademicSession,
    AuditLog,
    ParentProfile,
    School,
    SchoolClass,
    SchoolCounter,
    SchoolSettings,
    StudentProfile,
    TeacherPermission,
    TeacherProfile,
    User,
)
from apps.attendance.models import AttendanceEntry, AttendanceRecord, AttendanceSession
from apps.communication.models import Conversation, ConversationParticipant, Event, Message, Notice
from apps.exams.models import Exam, ExamSubject, Result, ScheduledExam, Test
from apps.fees.models import Concession, FeePayment, FeeStructure
from apps.gamification.models import Badge, Challenge, ChallengeResponse, UserBadge
from apps.homework.models import Homework, HomeworkSubmission
from apps.library.models import Book, BookIssue
from apps.materials.models import StudyMaterial
from apps.transport.models import BusRoute, BusStop
from core.sequences import generate_receipt_no, generate_school_code, generate_student_id, generate_teacher_id


def wipe_all_data():
    Message.objects.all().delete()
    ConversationParticipant.objects.all().delete()
    Conversation.objects.all().delete()
    ChallengeResponse.objects.all().delete()
    Challenge.objects.all().delete()
    UserBadge.objects.all().delete()
    Badge.objects.all().delete()
    StudyMaterial.objects.all().delete()
    BusStop.objects.all().delete()
    BusRoute.objects.all().delete()
    BookIssue.objects.all().delete()
    Book.objects.all().delete()
    Event.objects.all().delete()
    Notice.objects.all().delete()
    HomeworkSubmission.objects.all().delete()
    Homework.objects.all().delete()
    Result.objects.all().delete()
    ExamSubject.objects.all().delete()
    ScheduledExam.objects.all().delete()
    Test.objects.all().delete()
    Exam.objects.all().delete()
    Concession.objects.all().delete()
    FeePayment.objects.all().delete()
    FeeStructure.objects.all().delete()
    AttendanceEntry.objects.all().delete()
    AttendanceSession.objects.all().delete()
    AttendanceRecord.objects.all().delete()
    TimetableEntry.objects.all().delete()
    SchoolPeriod.objects.all().delete()
    Subject.objects.all().delete()
    SchoolCounter.objects.all().delete()
    StudentProfile.objects.all().delete()
    ParentProfile.objects.all().delete()
    TeacherPermission.objects.all().delete()
    TeacherProfile.objects.all().delete()
    SchoolClass.objects.all().delete()
    User.objects.filter(is_superuser=False).delete()
    School.objects.all().delete()


class Command(BaseCommand):
    help = "Seed complete demo data across all SMS modules."

    def handle(self, *args, **options):
        with transaction.atomic():
            wipe_all_data()

            school = School.objects.create(
                school_name="Green Valley Public School",
                school_code=generate_school_code(),
                school_address="123 Education Lane, Bangalore, Karnataka 560001",
                school_phone="+91-80-12345678",
                school_email="info@greenvalley.edu.in",
                website="https://greenvalley.edu.in",
                is_verified=True,
            )
            admin_user = User.objects.create_user(
                id=school.id,
                email="admin@greenvalley.edu.in",
                password="admin123",
                name="Dr. Rajesh Kumar",
                phone="+91-9876543210",
                role="schooladmin",
                school=school,
                is_verified=True,
            )

            # Subjects
            subject_defs = [
                ("Mathematics", "MATH"),
                ("English", "ENG"),
                ("Science", "SCI"),
                ("Social Studies", "SOC"),
                ("Hindi", "HIN"),
                ("Computer Science", "CS"),
            ]
            subjects = [
                Subject.objects.create(school=school, name=n, code=c, description=n)
                for n, c in subject_defs
            ]

            # Teachers
            teacher_defs = [
                ("Priya Sharma", "priya.sharma@greenvalley.edu.in", ["Mathematics"], "Senior Teacher", "M.Sc Mathematics", "8 years"),
                ("Anil Verma", "anil.verma@greenvalley.edu.in", ["English"], "Teacher", "M.A English", "5 years"),
                ("Sneha Patel", "sneha.patel@greenvalley.edu.in", ["Science"], "Teacher", "M.Sc Physics", "6 years"),
                ("Ramesh Gupta", "ramesh.gupta@greenvalley.edu.in", ["Social Studies"], "Teacher", "M.A History", "4 years"),
                ("Kavita Singh", "kavita.singh@greenvalley.edu.in", ["Hindi"], "Teacher", "M.A Hindi", "3 years"),
                ("Vikram Rao", "vikram.rao@greenvalley.edu.in", ["Computer Science"], "Teacher", "M.Tech CS", "7 years"),
            ]
            teachers = []
            for name, email, subjs, designation, qual, exp in teacher_defs:
                u = User.objects.create_user(
                    email=email, password="password123", name=name, role="teacher", school=school, is_verified=True
                )
                tp = TeacherProfile.objects.create(
                    id=u.id,
                    user=u,
                    school=school,
                    teacher_id=generate_teacher_id(school),
                    subjects=subjs,
                    designation=designation,
                    qualification=qual,
                    experience=exp,
                )
                TeacherPermission.objects.create(
                    teacher=tp,
                    school=school,
                    can_mark_attendance=True,
                    can_view_attendance=True,
                    can_assign_homework=True,
                    can_create_exam=True,
                    can_enter_marks=True,
                    can_post_notice=True,
                    can_manage_library=True,
                    can_daily_challenge=True,
                    can_award_badges=True,
                )
                teachers.append(tp)

            # Classes
            classes = []
            for i in range(4):
                name = "9" if i < 2 else "10"
                section = "A" if i % 2 == 0 else "B"
                cls = SchoolClass.objects.create(
                    school=school,
                    name=name,
                    section=section,
                    room=f"{name}{section}{i}",
                    class_teacher=teachers[i % len(teachers)],
                    subjects=[s.name for s in subjects],
                )
                cls.assigned_subjects.set(subjects)
                classes.append(cls)

            for i, tp in enumerate(teachers):
                c1 = classes[i % len(classes)]
                c2 = classes[(i + 1) % len(classes)]
                tp.assigned_classes.set([c1, c2])
                tp.classes = [f"{c1.name}-{c1.section}", f"{c2.name}-{c2.section}"]
                tp.save(update_fields=["classes"])

            # Students & Parents
            first_names = [
                "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan", "Krishna", "Ishaan",
                "Ananya", "Diya", "Aadhya", "Saanvi", "Pari", "Anika", "Navya", "Myra", "Sara", "Ira",
                "Rohan", "Karan", "Neha", "Pooja", "Rahul", "Siddharth", "Tanvi", "Riya", "Meera", "Kavya",
            ]
            last_names = ["Sharma", "Verma", "Patel", "Gupta", "Reddy", "Nair", "Iyer", "Singh", "Kumar", "Joshi"]
            blood_groups = ["A+", "B+", "O+", "AB+", "O-"]

            students = []
            for i in range(30):
                cls = classes[i % len(classes)]
                u = User.objects.create_user(
                    email=f"student{i + 1}@greenvalley.edu.in",
                    password="password123",
                    name=f"{first_names[i]} {last_names[i % len(last_names)]}",
                    phone=f"+91-98765{43210 + i:05d}",
                    role="student",
                    school=school,
                    is_verified=True,
                )
                sp = StudentProfile.objects.create(
                    id=u.id,
                    user=u,
                    school=school,
                    student_id=generate_student_id(school),
                    class_name=cls.name,
                    section=cls.section,
                    class_ref=cls,
                    roll_number=str((i % 10) + 1).zfill(3),
                    date_of_birth=date(2008 + (i // 10), (i % 12) + 1, (i % 28) + 1),
                    gender="male" if i % 2 == 0 else "female",
                    address=f"{i + 1} Sample Street, Bangalore",
                    blood_group=blood_groups[i % 5],
                    class_teacher=cls.class_teacher,
                    can_use_ai=True,
                    points=random.randint(50, 450),
                    streak_days=random.randint(2, 25),
                )
                students.append(sp)

            for i in range(15):
                c1, c2 = students[i * 2], students[i * 2 + 1]
                pu = User.objects.create_user(
                    email=f"parent{i + 1}@example.com",
                    password="password123",
                    name=f"{last_names[i % len(last_names)]} Family",
                    phone=f"+91-98765{11110 + i:05d}",
                    role="parent",
                    school=school,
                    is_verified=True,
                )
                pp = ParentProfile.objects.create(
                    id=pu.id, user=pu, school=school, relation=["father", "mother", "guardian"][i % 3]
                )
                c1.parent = pp
                c1.save(update_fields=["parent"])
                c2.parent = pp
                c2.save(update_fields=["parent"])

            # Periods & Timetable
            period_defs = [
                ("Period 1", "08:00", "08:45", False, 1, 1),
                ("Period 2", "08:45", "09:30", False, 2, 2),
                ("Break", "09:30", "09:45", True, None, 3),
                ("Period 3", "09:45", "10:30", False, 3, 4),
                ("Period 4", "10:30", "11:15", False, 4, 5),
                ("Lunch", "11:15", "11:45", True, None, 6),
                ("Period 5", "11:45", "12:30", False, 5, 7),
            ]
            for label, st, et, is_brk, pnum, order in period_defs:
                SchoolPeriod.objects.create(
                    school=school, label=label, start_time=st, end_time=et, is_break=is_brk, period_number=pnum, order=order
                )

            days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
            for cls in classes:
                for d_idx, day in enumerate(days):
                    for pnum in range(1, 6):
                        subj = subjects[(d_idx + pnum) % len(subjects)]
                        t = teachers[(d_idx + pnum) % len(teachers)]
                        TimetableEntry.objects.create(
                            school=school,
                            class_ref=cls,
                            teacher=t,
                            day=day,
                            period_number=pnum,
                            subject=subj.name,
                            start_time="08:00",
                            end_time="08:45",
                        )

            # Attendance (last 5 days)
            today = timezone.localdate()
            att_rows = []
            for d_offset in range(5):
                att_date = today - timedelta(days=d_offset)
                for sp in students:
                    att_rows.append(
                        AttendanceRecord(
                            school=school,
                            student=sp,
                            class_ref=sp.class_ref,
                            date=att_date,
                            status="absent" if (hash((sp.id, d_offset)) % 10 == 0) else "present",
                            marked_by_id=admin_user.id,
                            marked_by_role="admin",
                            marked_by_name=admin_user.name,
                        )
                    )
            AttendanceRecord.objects.bulk_create(att_rows)

            # Fees
            now = timezone.now()
            for cls_name in ("9", "10"):
                fs = FeeStructure.objects.create(
                    school=school,
                    class_name=cls_name,
                    title=f"Class {cls_name} Term 1 Tuition",
                    amount=Decimal("12000.00"),
                    due_date=today + timedelta(days=15),
                    frequency="quarterly",
                    academic_year="2026-2027",
                )
                for idx, sp in enumerate([s for s in students if s.class_name == cls_name]):
                    is_paid = idx % 2 == 0
                    FeePayment.objects.create(
                        school=school,
                        student=sp,
                        fee_structure=fs,
                        title=fs.title,
                        amount=fs.amount,
                        paid_amount=fs.amount if is_paid else Decimal("0.00"),
                        due_date=fs.due_date,
                        paid_date=now if is_paid else None,
                        status="paid" if is_paid else "pending",
                        payment_mode="online" if is_paid else "cash",
                        receipt_no=generate_receipt_no(school) if is_paid else None,
                    )

            # Exams, Tests & Results
            for cls in classes:
                test = Test.objects.create(
                    school=school,
                    title=f"Class {cls.name}-{cls.section} Math Unit Test",
                    class_ref=cls,
                    subject=subjects[0],
                    date=today + timedelta(days=5),
                    total_marks=50,
                    duration=45,
                    status="upcoming",
                )
                exam = Exam.objects.create(
                    school=school,
                    title=f"Mid-Term Mathematics ({cls.name}-{cls.section})",
                    class_name=cls.name,
                    section=cls.section,
                    subject="Mathematics",
                    date=today - timedelta(days=7),
                    total_marks=100,
                    passing_marks=33,
                    exam_type="mid-term",
                    created_by=teachers[0].user,
                    status="completed",
                )
                for sp in [s for s in students if s.class_ref_id == cls.id]:
                    Result.objects.create(
                        school=school,
                        source_type="exam",
                        exam=exam,
                        student=sp,
                        marks_obtained=random.randint(55, 98),
                        total_marks=100,
                        remarks="Consistent effort!",
                        entered_by=teachers[0].user,
                        is_published=True,
                        published_at=now,
                    )
                    Result.objects.create(
                        school=school,
                        source_type="test",
                        test=test,
                        student=sp,
                        marks_obtained=random.randint(28, 49),
                        total_marks=50,
                        entered_by=teachers[0].user,
                        is_published=True,
                        published_at=now,
                    )

            # Homework, Notices, Events, Library, Transport, Badges
            Homework.objects.create(
                school=school,
                title="Quadratic Equations Practice",
                description="Complete Exercises 4.1 and 4.2 in your notebook.",
                subject="Mathematics",
                class_name="10",
                section="A",
                due_date=now + timedelta(days=3),
                assigned_by=teachers[0].user,
                max_marks=20,
            )
            Notice.objects.create(
                school=school,
                title="Parent-Teacher Meeting",
                content="PTM for Classes 9 and 10 will be held this Saturday from 9:00 AM to 1:00 PM.",
                category="event",
                target_roles=["all"],
                posted_by=admin_user,
                is_pinned=True,
            )
            Event.objects.create(
                school=school,
                title="Annual Science Exhibition",
                description="Inter-house science models showcase in the main auditorium.",
                start_date=now + timedelta(days=10),
                end_date=now + timedelta(days=10, hours=5),
                event_type="cultural",
                venue="Main Auditorium",
                created_by=admin_user,
            )
            Book.objects.create(
                school=school,
                title="Concepts of Physics Vol. 1",
                author="H.C. Verma",
                isbn="978-8177091878",
                category="Science",
                total_copies=10,
                available_copies=10,
                shelf_number="S-12",
            )
            route = BusRoute.objects.create(
                school=school,
                route_name="Indiranagar - Koramangala",
                route_number="BUS-01",
                driver_name="Suresh Babu",
                driver_phone="+91-9845012345",
                vehicle_no="KA-01-AB-1234",
            )
            BusStop.objects.create(route=route, stop_name="Indiranagar Metro", timing="07:20 AM", fare=Decimal("1200"), order=1)
            route.students.add(*students[:5])

            Badge.objects.create(
                school=school,
                name="Math Wizard",
                description="Scored above 90% in Mathematics",
                icon="trophy",
                points=25,
            )
            Challenge.objects.create(
                school=school,
                class_name="10",
                question="What is the value of 12 × 12?",
                answer="144",
                subject="Mathematics",
                points=10,
                posted_by=teachers[0].user,
                expires_at=now + timedelta(days=2),
            )

            # Sample chat conversation
            conv = Conversation.objects.create(
                school=school,
                last_message="Welcome to Green Valley SMS!",
                last_message_at=now,
                last_sender_id=admin_user.id,
            )
            ConversationParticipant.objects.bulk_create(
                [
                    ConversationParticipant(conversation=conv, user=admin_user, role="schooladmin", name=admin_user.name),
                    ConversationParticipant(
                        conversation=conv, user=teachers[0].user, role="teacher", name=teachers[0].user.name, unread=1
                    ),
                ]
            )
            Message.objects.create(
                school=school,
                conversation=conv,
                sender=admin_user,
                sender_role="schooladmin",
                sender_name=admin_user.name,
                text="Welcome to Green Valley SMS!",
            )

        # Accountant & Receptionist users + HR, Front Office, Hostel, Inventory, Transport demo data
        for email, name, role in [
            ("accountant@greenvalley.edu", "Ramesh Adhikari", "accountant"),
            ("receptionist@greenvalley.edu", "Sita Gurung", "receptionist"),
        ]:
            if not User.objects.filter(email=email).exists():
                User.objects.create_user(
                    email=email, password="password123", name=name, role=role, school=school, is_verified=True
                )

        from apps.hr.models import Department, Designation, LeaveType, StaffProfile
        from apps.frontoffice.models import AdmissionEnquiry, VisitorLog
        from apps.hostel.models import Hostel, HostelRoom
        from apps.inventory.models import InventoryCategory, InventoryItem
        from apps.transport.models import BusTrip, Driver, Vehicle

        dept, _ = Department.objects.get_or_create(school=school, name="Academics", defaults={"code": "ACAD"})
        desig, _ = Designation.objects.get_or_create(school=school, name="Senior Teacher", defaults={"department": dept})
        LeaveType.objects.get_or_create(school=school, name="Casual Leave", defaults={"annual_quota": 12})
        LeaveType.objects.get_or_create(school=school, name="Sick Leave", defaults={"annual_quota": 10})
        if teachers:
            StaffProfile.objects.get_or_create(
                school=school,
                employee_code="EMP-001",
                defaults={
                    "user": teachers[0].user,
                    "full_name": teachers[0].user.name,
                    "email": teachers[0].user.email,
                    "department": dept,
                    "designation": desig,
                },
            )

        if not VisitorLog.objects.filter(school=school).exists():
            VisitorLog.objects.create(
                school=school, visitor_name="Hari Thapa", phone="9800000001", purpose="Admission Inquiry", person_to_meet="Principal", pass_number="VP-101"
            )
        if not AdmissionEnquiry.objects.filter(school=school).exists():
            AdmissionEnquiry.objects.create(
                school=school, student_name="Aarav Thapa", parent_name="Hari Thapa", phone="9800000001", target_grade="Grade 5", source="walk-in"
            )

        hostel, _ = Hostel.objects.get_or_create(school=school, name="Everest Boys Hostel", defaults={"hostel_type": "boys", "warden_name": "Ram Karki"})
        HostelRoom.objects.get_or_create(school=school, hostel=hostel, room_number="101", defaults={"capacity": 2, "monthly_fee": 4500})

        cat, _ = InventoryCategory.objects.get_or_create(school=school, name="IT Equipment")
        InventoryItem.objects.get_or_create(school=school, name="Smart Projector", defaults={"sku": "PROJ-01", "category": cat, "quantity": 8, "min_stock_level": 3})

        veh, _ = Vehicle.objects.get_or_create(school=school, plate_number="BA-1-PA-1234", defaults={"model": "Tata Starbus", "capacity": 40})
        drv, _ = Driver.objects.get_or_create(school=school, name="Bikram Lama", defaults={"phone": "9800000002", "license_number": "LIC-9988", "vehicle": veh})
        route = BusRoute.objects.filter(school=school).first()
        if route and not BusTrip.objects.filter(school=school).exists():
            BusTrip.objects.create(school=school, route=route, vehicle=veh, driver=drv, status="in_progress", current_stop="Main Chowk")

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {school.school_name} ({school.school_code}) with full demo data across all modules!"
            )
        )
