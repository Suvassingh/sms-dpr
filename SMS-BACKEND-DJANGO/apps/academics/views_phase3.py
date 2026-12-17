from rest_framework.views import APIView
from apps.academics.models import Classroom, LessonPlan, Syllabus
from core.permissions import is_role
from core.responses import fail, ok


class ClassroomListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin")()]
        return [is_role("schooladmin", "teacher")()]

    def get(self, request):
        rooms = Classroom.objects.filter(school=request.school).order_by("room_number")
        return ok(
            data=[
                {
                    "_id": str(r.id),
                    "id": str(r.id),
                    "roomNumber": r.room_number,
                    "building": r.building,
                    "capacity": r.capacity,
                    "roomType": r.room_type,
                }
                for r in rooms
            ]
        )

    def post(self, request):
        rn = (request.data.get("roomNumber") or "").strip()
        if not rn:
            return fail("roomNumber required.", 400)
        r = Classroom.objects.create(
            school=request.school,
            room_number=rn,
            building=request.data.get("building") or "",
            capacity=int(request.data.get("capacity") or 40),
            room_type=request.data.get("roomType") or "classroom",
        )
        return ok(data={"_id": str(r.id), "roomNumber": r.room_number, "building": r.building, "capacity": r.capacity, "roomType": r.room_type}, status_code=201)


class LessonPlanListCreateView(APIView):
    permission_classes = [is_role("schooladmin", "teacher")]

    def get(self, request):
        qs = LessonPlan.objects.filter(school=request.school).select_related("teacher", "class_ref").order_by("-created_at")
        return ok(
            data=[
                {
                    "_id": str(lp.id),
                    "id": str(lp.id),
                    "subject": lp.subject,
                    "title": lp.title,
                    "topic": lp.topic,
                    "content": lp.content,
                    "status": lp.status,
                    "teacherName": lp.teacher.name if lp.teacher else "",
                    "className": f"{lp.class_ref.name}-{lp.class_ref.section}" if lp.class_ref else "",
                }
                for lp in qs
            ]
        )

    def post(self, request):
        lp = LessonPlan.objects.create(
            school=request.school,
            teacher=request.user,
            class_ref_id=request.data.get("classId") or None,
            subject=request.data.get("subject") or "",
            title=request.data.get("title") or "",
            topic=request.data.get("topic") or "",
            content=request.data.get("content") or "",
            status=request.data.get("status") or "draft",
        )
        return ok(data={"_id": str(lp.id), "title": lp.title, "status": lp.status}, message="Lesson plan saved.", status_code=201)


class SyllabusListCreateView(APIView):
    permission_classes = [is_role("schooladmin", "teacher")]

    def get(self, request):
        qs = Syllabus.objects.filter(school=request.school).select_related("class_ref")
        return ok(
            data=[
                {
                    "_id": str(s.id),
                    "id": str(s.id),
                    "subject": s.subject,
                    "title": s.title,
                    "topics": s.topics or [],
                    "className": f"{s.class_ref.name}-{s.class_ref.section}" if s.class_ref else "",
                }
                for s in qs
            ]
        )

    def post(self, request):
        s = Syllabus.objects.create(
            school=request.school,
            class_ref_id=request.data.get("classId") or None,
            subject=request.data.get("subject") or "",
            title=request.data.get("title") or "",
            topics=request.data.get("topics") or [],
        )
        return ok(data={"_id": str(s.id), "title": s.title, "topics": s.topics}, message="Syllabus created.", status_code=201)
