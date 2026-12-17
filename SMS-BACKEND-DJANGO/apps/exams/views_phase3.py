from rest_framework.views import APIView
from apps.exams.models import ExamTypeConfig, GradingScale
from core.permissions import is_role
from core.responses import fail, ok


class ExamTypeListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin")()]
        return [is_role("schooladmin", "teacher")()]

    def get(self, request):
        items = ExamTypeConfig.objects.filter(school=request.school).order_by("name")
        return ok(data=[{"_id": str(i.id), "id": str(i.id), "name": i.name, "code": i.code, "weightage": i.weightage} for i in items])

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        code = (request.data.get("code") or "").strip().lower()
        if not name or not code:
            return fail("name and code required.", 400)
        obj, _ = ExamTypeConfig.objects.get_or_create(
            school=request.school, code=code, defaults={"name": name, "weightage": int(request.data.get("weightage") or 100)}
        )
        return ok(data={"_id": str(obj.id), "name": obj.name, "code": obj.code, "weightage": obj.weightage}, status_code=201)


class GradingScaleListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin")()]
        return [is_role("schooladmin", "teacher")()]

    def get(self, request):
        scales = GradingScale.objects.filter(school=request.school)
        return ok(data=[{"_id": str(s.id), "id": str(s.id), "name": s.name, "isDefault": s.is_default, "bands": s.bands} for s in scales])

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        bands = request.data.get("bands") or []
        if not name or not bands:
            return fail("name and bands[] required.", 400)
        s = GradingScale.objects.create(school=request.school, name=name, is_default=bool(request.data.get("isDefault", True)), bands=bands)
        return ok(data={"_id": str(s.id), "name": s.name, "isDefault": s.is_default, "bands": s.bands}, status_code=201)
