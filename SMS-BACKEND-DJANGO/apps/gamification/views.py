from datetime import datetime, timedelta, timezone as dt_tz
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import StudentProfile, TeacherProfile
from apps.gamification.models import Badge, Challenge, ChallengeResponse, UserBadge
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok


def _parse_dt(val) -> datetime:
    if isinstance(val, datetime):
        return val
    dt = datetime.fromisoformat(str(val).strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=dt_tz.utc)
    return dt


def _serialize_badge(b: Badge) -> dict:
    return {
        "_id": str(b.id),
        "id": str(b.id),
        "school": str(b.school_id),
        "name": b.name,
        "description": b.description,
        "icon": b.icon,
        "color": b.color,
        "criteria": b.criteria,
        "points": b.points,
    }


def _serialize_user_badge(ub: UserBadge) -> dict:
    return {
        "_id": str(ub.id),
        "id": str(ub.id),
        "school": str(ub.school_id),
        "badge": _serialize_badge(ub.badge),
        "awardedTo": str(ub.awarded_to_id),
        "awardedToModel": ub.awarded_to_model,
        "reason": ub.reason,
        "awardedAt": ub.awarded_at.isoformat() if ub.awarded_at else None,
    }


def _serialize_challenge(c: Challenge, include_answer: bool = False) -> dict:
    data = {
        "_id": str(c.id),
        "id": str(c.id),
        "school": str(c.school_id),
        "class": c.class_name,
        "section": c.section,
        "question": c.question,
        "subject": c.subject,
        "points": c.points,
        "postedBy": {"_id": str(c.posted_by_id), "name": c.posted_by.name} if c.posted_by else None,
        "expiresAt": c.expires_at.isoformat(),
        "isActive": c.is_active,
        "responses": [
            {
                "_id": str(r.id),
                "student": str(r.student.user_id),
                "answer": r.answer,
                "isCorrect": r.is_correct,
                "pointsEarned": r.points_earned,
                "submittedAt": r.submitted_at.isoformat() if r.submitted_at else None,
            }
            for r in c.responses.select_related("student").all()
        ],
    }
    if include_answer:
        data["answer"] = c.answer
    return data


class BadgeListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("schooladmin")()]
        return [IsAuthenticated()]

    def get(self, request):
        badges = Badge.objects.filter(school=request.school)
        return ok(data=[_serialize_badge(b) for b in badges])

    def post(self, request):
        b = Badge.objects.create(
            school=request.school,
            name=request.data.get("name") or "",
            description=request.data.get("description") or "",
            icon=request.data.get("icon") or "trophy",
            color=request.data.get("color") or "#FFD700",
            criteria=request.data.get("criteria") or "",
            points=int(request.data.get("points") or 10),
        )
        return ok(data=_serialize_badge(b), message="Badge created.", status_code=201)


@api_view(["POST"])
@permission_classes([is_role("schooladmin", "teacher"), has_teacher_perm("canAwardBadges")])
def award_badge(request):
    badge_id = request.data.get("badgeId")
    awarded_to = request.data.get("awardedTo")
    awarded_to_model = request.data.get("awardedToModel") or "Student"
    reason = request.data.get("reason") or ""

    badge = Badge.objects.filter(id=badge_id, school=request.school).first()
    if not badge:
        return fail("Badge not found.", 404)

    with transaction.atomic():
        ub = UserBadge.objects.create(
            school=request.school,
            badge=badge,
            awarded_to_id=awarded_to,
            awarded_to_model=awarded_to_model,
            awarded_by=request.user,
            reason=reason,
        )
        if awarded_to_model == "Student":
            sp = StudentProfile.objects.filter(user_id=awarded_to, school=request.school).first()
            if sp:
                badges = list(sp.badges or [])
                if badge.name not in badges:
                    badges.append(badge.name)
                sp.badges = badges
                sp.points += badge.points
                sp.save(update_fields=["badges", "points"])
        else:
            tp = TeacherProfile.objects.filter(user_id=awarded_to, school=request.school).first()
            if tp:
                badges = list(tp.badges or [])
                if badge.name not in badges:
                    badges.append(badge.name)
                tp.badges = badges
                tp.points += badge.points
                tp.save(update_fields=["badges", "points"])

    return ok(data=_serialize_user_badge(ub), message="Badge awarded!", status_code=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_user_badges(request, user_id=None):
    target_id = user_id or str(request.user.id)
    ubs = UserBadge.objects.filter(awarded_to_id=target_id, school=request.school).select_related("badge")
    return ok(data=[_serialize_user_badge(u) for u in ubs])


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_leaderboard(request):
    qs = StudentProfile.objects.filter(school=request.school, user__is_active=True).select_related("user")
    if request.query_params.get("class"):
        qs = qs.filter(class_name=request.query_params["class"])
    students = qs.order_by("-points")[:20]
    ranked = [
        {
            "rank": i + 1,
            "_id": str(s.user_id),
            "id": str(s.user_id),
            "name": s.user.name,
            "studentId": s.student_id,
            "class": s.class_name,
            "section": s.section,
            "points": s.points,
            "streakDays": s.streak_days,
            "badges": s.badges or [],
            "photo": s.user.photo,
        }
        for i, s in enumerate(students)
    ]
    return ok(data=ranked)


@api_view(["GET"])
@permission_classes([is_role("student")])
def get_my_rank(request):
    sp = request.user.student_profile
    above = StudentProfile.objects.filter(
        school=request.school, class_name=sp.class_name, points__gt=sp.points
    ).count()
    return ok(rank=above + 1, points=sp.points, streakDays=sp.streak_days)


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "teacher")])
def get_star_student(request):
    qs = StudentProfile.objects.filter(school=request.school, user__is_active=True).select_related("user")
    if request.query_params.get("class"):
        qs = qs.filter(class_name=request.query_params["class"])
    star = qs.order_by("-points", "-streak_days").first()
    if not star:
        return ok(data=None)
    return ok(
        data={
            "_id": str(star.user_id),
            "id": str(star.user_id),
            "name": star.user.name,
            "studentId": star.student_id,
            "class": star.class_name,
            "points": star.points,
            "streakDays": star.streak_days,
            "badges": star.badges or [],
            "photo": star.user.photo,
        }
    )


class ChallengeListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [is_role("teacher", "schooladmin")(), has_teacher_perm("canDailyChallenge")()]
        return [IsAuthenticated()]

    def get(self, request):
        qs = (
            Challenge.objects.filter(school=request.school, is_active=True, expires_at__gte=timezone.now())
            .select_related("posted_by")
            .prefetch_related("responses__student")
        )
        if request.user.role == "student":
            qs = qs.filter(class_name=request.user.student_profile.class_name)
        return ok(data=[_serialize_challenge(c, include_answer=False) for c in qs])

    def post(self, request):
        expires_at = (
            _parse_dt(request.data["expiresAt"])
            if request.data.get("expiresAt")
            else timezone.now() + timedelta(hours=24)
        )
        c = Challenge.objects.create(
            school=request.school,
            class_name=request.data.get("class") or "",
            section=request.data.get("section") or "",
            question=request.data.get("question") or "",
            answer=request.data.get("answer") or "",
            subject=request.data.get("subject") or "",
            points=int(request.data.get("points") or 5),
            posted_by=request.user,
            expires_at=expires_at,
        )
        return ok(data=_serialize_challenge(c, include_answer=True), message="Challenge posted!", status_code=201)


@api_view(["POST"])
@permission_classes([is_role("student")])
def answer_challenge(request, pk):
    c = Challenge.objects.filter(
        id=pk, school=request.school, is_active=True, expires_at__gte=timezone.now()
    ).first()
    if not c:
        return fail("Challenge not found or expired.", 404)
    sp = request.user.student_profile
    if ChallengeResponse.objects.filter(challenge=c, student=sp).exists():
        return fail("Already answered.", 400)

    ans = (request.data.get("answer") or "").strip()
    is_correct = ans.lower() == c.answer.strip().lower()
    pts = c.points if is_correct else 0
    ChallengeResponse.objects.create(
        challenge=c, student=sp, answer=ans, is_correct=is_correct, points_earned=pts
    )
    if is_correct:
        StudentProfile.objects.filter(pk=sp.pk).update(points=F("points") + pts)
    return ok(
        isCorrect=is_correct,
        pointsEarned=pts,
        message=f"Correct! Points earned: {pts}" if is_correct else "Wrong answer. Try next time!",
    )


class MoodView(APIView):
    permission_classes = [is_role("student")]

    def get(self, request):
        return ok(data=request.user.student_profile.mood_history or [])

    def post(self, request):
        mood = request.data.get("mood")
        if mood not in ("happy", "okay", "sad", "stressed", "excited", "confused"):
            return fail("Invalid mood.", 400)
        sp = request.user.student_profile
        history = list(sp.mood_history or [])
        history.append({"mood": mood, "date": timezone.now().isoformat()})
        if len(history) > 30:
            history = history[-30:]
        sp.mood_history = history
        sp.save(update_fields=["mood_history"])
        return ok(data={"mood": mood, "points": 1}, message="Mood recorded!")
