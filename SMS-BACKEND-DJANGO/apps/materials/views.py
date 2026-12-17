import os
from django.db.models import F, Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.materials.models import StudyMaterial
from core.limits import check_storage_limit
from core.permissions import is_role
from core.responses import fail, ok

ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".txt"}
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


def _serialize_material(m: StudyMaterial) -> dict:
    ub = None
    if m.uploaded_by:
        tid = getattr(getattr(m.uploaded_by, "teacher_profile", None), "teacher_id", "")
        ub = {"_id": str(m.uploaded_by_id), "name": m.uploaded_by.name, "teacherId": tid}
    return {
        "_id": str(m.id),
        "id": str(m.id),
        "school": str(m.school_id),
        "title": m.title,
        "description": m.description,
        "subject": m.subject,
        "class": m.class_name,
        "section": m.section,
        "type": m.type,
        "fileUrl": m.file_url,
        "filePublicId": m.file_public_id,
        "fileName": m.file_name,
        "uploadedBy": ub,
        "uploaderName": m.uploader_name,
        "downloads": m.downloads,
        "createdAt": m.created_at.isoformat() if m.created_at else None,
    }


class StudyMaterialListCreateView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin", "teacher")()]
        return [IsAuthenticated()]

    def get(self, request):
        qs = StudyMaterial.objects.filter(school=request.school).select_related("uploaded_by__teacher_profile")
        if request.user.role == "student":
            sp = request.user.student_profile
            qs = qs.filter(class_name=sp.class_name)
            if sp.section:
                qs = qs.filter(Q(section=sp.section) | Q(section=""))
        elif request.user.role == "teacher":
            assigned = list(request.user.teacher_profile.assigned_classes.all())
            if not assigned:
                return ok(data=[])
            cond = Q()
            for c in assigned:
                cond |= Q(class_name=c.name, section=c.section) | Q(class_name=c.name, section="")
            qs = qs.filter(cond)
        else:
            if request.query_params.get("class"):
                qs = qs.filter(class_name=request.query_params["class"])
            if request.query_params.get("section"):
                qs = qs.filter(section=request.query_params["section"])

        if request.query_params.get("subject"):
            qs = qs.filter(subject__icontains=request.query_params["subject"])

        items = [_serialize_material(m) for m in qs.order_by("-created_at")]
        return ok(data=items, count=len(items))

    def post(self, request):
        title = (request.data.get("title") or "").strip()
        subject = (request.data.get("subject") or "").strip()
        cls = (request.data.get("class") or "").strip()
        uploaded_file = request.FILES.get("file")

        if not title or not subject or not cls:
            return fail("title, subject and class are required.", 400)
        if not uploaded_file:
            return fail("A file is required.", 400)

        ext = os.path.splitext(uploaded_file.name)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            return fail(f"File type not allowed. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}", 400)
        if uploaded_file.size > MAX_FILE_SIZE:
            return fail("File exceeds 20 MB limit.", 400)
        allowed_storage, storage_msg = check_storage_limit(request.school, int(uploaded_file.size or 0))
        if not allowed_storage:
            return fail(storage_msg, 403)

        if request.user.role == "teacher":
            allowed = any(c.name == cls for c in request.user.teacher_profile.assigned_classes.all())
            if not allowed:
                return fail("You can only upload materials for your assigned classes.", 403)

        mat = StudyMaterial.objects.create(
            school=request.school,
            title=title,
            description=request.data.get("description") or "",
            subject=subject,
            class_name=cls,
            section=request.data.get("section") or "",
            type=request.data.get("type") or "pdf",
            file=uploaded_file,
            file_name=uploaded_file.name,
            uploaded_by=request.user,
            uploader_name=request.user.name,
        )
        mat.file_url = request.build_absolute_uri(mat.file.url)
        mat.file_public_id = os.path.basename(mat.file.name)
        mat.save(update_fields=["file_url", "file_public_id"])
        return ok(data=_serialize_material(mat), message="Material uploaded.", status_code=201)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def increment_download(request, pk):
    mat = StudyMaterial.objects.filter(id=pk, school=request.school).first()
    if not mat:
        return fail("Material not found.", 404)
    StudyMaterial.objects.filter(pk=mat.pk).update(downloads=F("downloads") + 1)
    mat.refresh_from_db()
    return ok(data={"downloads": mat.downloads, "fileUrl": mat.file_url})


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin", "teacher")])
def delete_material(request, pk):
    qs = StudyMaterial.objects.filter(id=pk, school=request.school)
    if request.user.role == "teacher":
        qs = qs.filter(uploaded_by=request.user)
    mat = qs.first()
    if not mat:
        return fail("Material not found or access denied.", 404)
    if mat.file:
        mat.file.delete(save=False)
    mat.delete()
    return ok(message="Material deleted.")
