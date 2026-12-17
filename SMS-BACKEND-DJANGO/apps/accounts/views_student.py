from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from apps.accounts.models import StudentProfile
from apps.accounts.serializers import serialize_any_user, serialize_student
from core.permissions import is_role
from core.responses import fail, ok


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def student_me(request):
    return ok(data=serialize_any_user(request.user))


@api_view(["POST"])
@permission_classes([is_role("student")])
def save_mood(request):
    mood = request.data.get("mood")
    profile = request.user.student_profile
    history = list(profile.mood_history or [])
    history.append({"mood": mood, "date": timezone.now().isoformat()})
    profile.mood_history = history
    profile.save(update_fields=["mood_history"])
    return ok(message="Mood saved!")


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def student_profile_detail(request, pk):
    student = (
        StudentProfile.objects.select_related("user", "school", "class_teacher__user", "parent__user")
        .filter(user_id=pk, school=request.school)
        .first()
    )
    if not student:
        return fail("Student not found.", 404)
    return ok(data=serialize_student(student, populate_school=False, populate_relations=True))
