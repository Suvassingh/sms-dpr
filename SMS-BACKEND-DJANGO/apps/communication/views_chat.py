from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from apps.accounts.models import SchoolClass, StudentProfile, TeacherProfile, User
from apps.communication.models import Conversation, ConversationParticipant, Message
from core.responses import fail, ok


def serialize_conversation(conv: Conversation) -> dict:
    return {
        "_id": str(conv.id),
        "id": str(conv.id),
        "school": str(conv.school_id),
        "participants": [
            {
                "userId": str(p.user_id),
                "role": p.role,
                "name": p.name,
                "unread": p.unread,
            }
            for p in conv.participants.all()
        ],
        "lastMessage": conv.last_message,
        "lastMessageAt": conv.last_message_at.isoformat() if conv.last_message_at else None,
        "lastSenderId": str(conv.last_sender_id) if conv.last_sender_id else None,
    }


def serialize_message(msg: Message) -> dict:
    return {
        "_id": str(msg.id),
        "id": str(msg.id),
        "conversation": str(msg.conversation_id),
        "conversationId": str(msg.conversation_id),
        "sender": str(msg.sender_id),
        "senderRole": msg.sender_role,
        "senderName": msg.sender_name,
        "text": msg.text,
        "read": msg.read,
        "readAt": msg.read_at.isoformat() if msg.read_at else None,
        "createdAt": msg.created_at.isoformat() if msg.created_at else None,
    }


def _find_two_user_conversation(school, user_a_id, user_b_id):
    return (
        Conversation.objects.filter(school=school, participants__user_id=user_a_id)
        .filter(participants__user_id=user_b_id)
        .prefetch_related("participants")
        .first()
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_contacts(request):
    user = request.user
    role = user.role
    school = getattr(request, "school", None) or user.school
    contacts = []

    admin_user = User.objects.filter(school=school, role="schooladmin").first()
    admin_entry = (
        [
            {
                "id": str(admin_user.id),
                "name": admin_user.name or school.school_name or "Admin",
                "role": "schooladmin",
                "subtitle": "School Admin",
                "avatar": "",
            }
        ]
        if admin_user and role != "schooladmin"
        else []
    )
    if role in ("accountant", "receptionist"):
        contacts.extend(admin_entry)

    if role == "student":
        sp = user.student_profile
        my_cls = (sp.class_name or "").strip()
        my_sec = (sp.section or "").strip().upper()
        teachers = []
        if my_cls:
            cls_qs = SchoolClass.objects.filter(school=school, name=my_cls)
            if my_sec:
                cls_qs = cls_qs.filter(section=my_sec)
            cls_ids = list(cls_qs.values_list("id", flat=True))
            if cls_ids:
                teachers = list(
                    TeacherProfile.objects.filter(
                        school=school, user__is_active=True, assigned_classes__id__in=cls_ids
                    )
                    .select_related("user")
                    .distinct()
                )
        if sp.class_teacher and all(t.id != sp.class_teacher_id for t in teachers):
            if sp.class_teacher.user.is_active:
                teachers.append(sp.class_teacher)

        contacts = admin_entry + [
            {
                "id": str(t.user_id),
                "name": t.user.name,
                "role": "teacher",
                "subtitle": t.designation or "Teacher",
                "avatar": t.user.photo or "",
            }
            for t in teachers
        ]

    elif role == "teacher":
        assigned = list(user.teacher_profile.assigned_classes.all())
        students = []
        if assigned:
            cond = Q()
            for c in assigned:
                cond |= Q(class_name=c.name, section=c.section)
            students = list(
                StudentProfile.objects.filter(school=school, user__is_active=True)
                .filter(cond)
                .select_related("user")
            )
        contacts = admin_entry + [
            {
                "id": str(s.user_id),
                "name": s.user.name,
                "role": "student",
                "subtitle": f"Class {s.class_name}{'-' + s.section if s.section else ''}",
                "avatar": s.user.photo or "",
            }
            for s in students
        ]

    elif role == "schooladmin":
        teachers = TeacherProfile.objects.filter(school=school, user__is_active=True).select_related("user")
        students = StudentProfile.objects.filter(school=school, user__is_active=True).select_related("user")
        contacts = [
            {
                "id": str(t.user_id),
                "name": t.user.name,
                "role": "teacher",
                "subtitle": t.designation or "Teacher",
                "avatar": t.user.photo or "",
            }
            for t in teachers
        ] + [
            {
                "id": str(s.user_id),
                "name": s.user.name,
                "role": "student",
                "subtitle": f"Class {s.class_name}{'-' + s.section if s.section else ''}",
                "avatar": s.user.photo or "",
            }
            for s in students
        ]

    elif role == "parent":
        pp = user.parent_profile
        ct_ids = [
            cid
            for cid in pp.students.exclude(class_teacher__isnull=True).values_list("class_teacher_id", flat=True)
        ]
        teachers = (
            list(TeacherProfile.objects.filter(id__in=ct_ids, school=school, user__is_active=True).select_related("user"))
            if ct_ids
            else []
        )
        contacts = admin_entry + [
            {
                "id": str(t.user_id),
                "name": t.user.name,
                "role": "teacher",
                "subtitle": t.designation or "Teacher",
                "avatar": t.user.photo or "",
            }
            for t in teachers
        ]

    # Enrich with existing conversations in bulk
    my_convs = list(
        Conversation.objects.filter(school=school, participants__user=user).prefetch_related("participants")
    )
    conv_by_other = {}
    for conv in my_convs:
        parts = list(conv.participants.all())
        me = next((p for p in parts if p.user_id == user.id), None)
        other = next((p for p in parts if p.user_id != user.id), None)
        if other:
            conv_by_other[str(other.user_id)] = (conv, me.unread if me else 0)

    enriched = []
    for c in contacts:
        match = conv_by_other.get(c["id"])
        if match:
            conv, unread = match
            enriched.append(
                {
                    **c,
                    "conversationId": str(conv.id),
                    "lastMessage": conv.last_message or "",
                    "time": conv.last_message_at.isoformat() if conv.last_message_at else None,
                    "_ts": conv.last_message_at.timestamp() if conv.last_message_at else 0,
                    "unread": unread,
                }
            )
        else:
            enriched.append(
                {**c, "conversationId": None, "lastMessage": "", "time": None, "_ts": 0, "unread": 0}
            )

    enriched.sort(key=lambda x: (-x["_ts"] if x["time"] else 1, x["name"].lower()))
    for item in enriched:
        item.pop("_ts", None)

    return ok(contacts=enriched)


class ConversationListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        convs = (
            Conversation.objects.filter(school=request.school, participants__user=request.user)
            .prefetch_related("participants")
            .order_by("-last_message_at")
        )
        result = []
        for conv in convs:
            parts = list(conv.participants.all())
            me = next((p for p in parts if p.user_id == request.user.id), None)
            other = next((p for p in parts if p.user_id != request.user.id), None)
            result.append(
                {
                    "id": str(conv.id),
                    "conversationId": str(conv.id),
                    "name": other.name if other else "Unknown",
                    "role": other.role if other else "",
                    "lastMessage": conv.last_message,
                    "time": conv.last_message_at.isoformat() if conv.last_message_at else None,
                    "unread": me.unread if me else 0,
                    "targetUserId": str(other.user_id) if other else None,
                    "targetRole": other.role if other else None,
                }
            )
        return ok(conversations=result)

    def post(self, request):
        target_user_id = request.data.get("targetUserId")
        target_role = request.data.get("targetRole")
        if not target_user_id or not target_role:
            return fail("targetUserId and targetRole required.", 400)
        if target_role not in ("teacher", "student", "schooladmin", "parent"):
            return fail("Invalid targetRole.", 400)

        if request.user.role == "student" and target_role == "teacher":
            sp = request.user.student_profile
            target_tp = (
                TeacherProfile.objects.prefetch_related("assigned_classes")
                .filter(user_id=target_user_id, school=request.school)
                .first()
            )
            if not target_tp:
                return fail("Teacher not found.", 404)
            is_direct = sp.class_teacher_id and str(sp.class_teacher.user_id) == str(target_user_id)
            my_cls = (sp.class_name or "").strip().lower()
            my_sec = (sp.section or "").strip().upper()
            is_assigned = any(
                c.name.strip().lower() == my_cls and (not my_sec or c.section.upper() == my_sec)
                for c in target_tp.assigned_classes.all()
            )
            if not is_direct and not is_assigned:
                return fail("You can only chat with teachers assigned to your class.", 403)

        conv = _find_two_user_conversation(request.school, request.user.id, target_user_id)
        if not conv:
            target_user = User.objects.filter(id=target_user_id, role=target_role, school=request.school).first()
            if not target_user:
                return fail("Target user not found.", 404)
            with transaction.atomic():
                conv = Conversation.objects.create(
                    school=request.school,
                    last_message="",
                    last_message_at=timezone.now(),
                )
                ConversationParticipant.objects.bulk_create(
                    [
                        ConversationParticipant(
                            conversation=conv, user=request.user, role=request.user.role, name=request.user.name
                        ),
                        ConversationParticipant(
                            conversation=conv, user=target_user, role=target_role, name=target_user.name
                        ),
                    ]
                )
            conv = Conversation.objects.prefetch_related("participants").get(pk=conv.pk)

        return ok(conversationId=str(conv.id), conversation=serialize_conversation(conv))


class ConversationMessagesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        conv = Conversation.objects.filter(id=conversation_id, participants__user=request.user).first()
        if not conv:
            return fail("Conversation not found.", 404)
        page = max(1, int(request.query_params.get("page") or 1))
        limit = max(1, int(request.query_params.get("limit") or 50))
        offset = (page - 1) * limit

        msgs = list(Message.objects.filter(conversation=conv).order_by("-created_at")[offset : offset + limit])
        Message.objects.filter(conversation=conv, read=False).exclude(sender=request.user).update(
            read=True, read_at=timezone.now()
        )
        ConversationParticipant.objects.filter(conversation=conv, user=request.user).update(unread=0)

        msgs.reverse()
        return ok(messages=[serialize_message(m) for m in msgs])

    def post(self, request, conversation_id):
        text = (request.data.get("text") or "").strip()
        if not text:
            return fail("Message text required.", 400)
        conv = Conversation.objects.filter(
            id=conversation_id, school=request.school, participants__user=request.user
        ).first()
        if not conv:
            return fail("Conversation not found.", 404)

        with transaction.atomic():
            msg = Message.objects.create(
                school=request.school,
                conversation=conv,
                sender=request.user,
                sender_role=request.user.role,
                sender_name=request.user.name,
                text=text[:2000],
            )
            conv.last_message = msg.text
            conv.last_message_at = timezone.now()
            conv.last_sender_id = request.user.id
            conv.save(update_fields=["last_message", "last_message_at", "last_sender_id"])
            ConversationParticipant.objects.filter(conversation=conv).exclude(user=request.user).update(
                unread=F("unread") + 1
            )
        return ok(status_code=201, message=serialize_message(msg))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_unread_count(request):
    parts = ConversationParticipant.objects.filter(
        user=request.user, conversation__school=request.school, unread__gt=0
    )
    unread = [{"conversationId": str(p.conversation_id), "count": p.unread} for p in parts]
    return ok(unread=unread)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_message(request, message_id):
    msg = Message.objects.filter(id=message_id, sender=request.user).first()
    if not msg:
        return fail("Message not found.", 404)
    msg.delete()
    return ok(message="Message deleted.")
