import asyncio
import json
from urllib.parse import parse_qs
import jwt
from asgiref.sync import sync_to_async
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone


class InMemoryHub:
    def __init__(self):
        self.rooms: dict[str, set] = {}
        self.online_users: dict[str, set] = {}

    def join(self, room: str, send_fn):
        self.rooms.setdefault(room, set()).add(send_fn)

    def leave(self, room: str, send_fn):
        members = self.rooms.get(room)
        if members:
            members.discard(send_fn)
            if not members:
                self.rooms.pop(room, None)

    def leave_all(self, send_fn):
        for room in list(self.rooms.keys()):
            self.leave(room, send_fn)

    async def broadcast(self, room: str, event: str, data: dict, exclude=None):
        members = list(self.rooms.get(room, ()))
        if not members:
            return
        frame = json.dumps({"event": event, "data": data})
        await asyncio.gather(
            *(fn(frame) for fn in members if fn is not exclude),
            return_exceptions=True,
        )

    def mark_online(self, user_id: str, conn_id: int) -> bool:
        s = self.online_users.setdefault(user_id, set())
        was_empty = len(s) == 0
        s.add(conn_id)
        return was_empty

    def mark_offline(self, user_id: str, conn_id: int) -> bool:
        s = self.online_users.get(user_id)
        if not s:
            return False
        s.discard(conn_id)
        if not s:
            self.online_users.pop(user_id, None)
            return True
        return False

    def is_online(self, user_id: str) -> bool:
        return bool(self.online_users.get(user_id))


hub = InMemoryHub()


@sync_to_async(thread_sensitive=False)
def _authenticate_token(token: str):
    from apps.accounts.models import User

    if not token:
        return None
    try:
        decoded = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    uid = decoded.get("id")
    role = decoded.get("role")
    if not uid or not role:
        return None
    user = User.objects.filter(id=uid, role=role, is_active=True).first()
    return user


@sync_to_async(thread_sensitive=False)
def _can_join_conversation(conv_id: str, user_id) -> bool:
    from apps.communication.models import Conversation

    return Conversation.objects.filter(id=conv_id, participants__user_id=user_id).exists()


@sync_to_async(thread_sensitive=False)
def _persist_message(user, conv_id: str, text: str, other_online_check):
    from apps.communication.models import Conversation, ConversationParticipant, Message

    conv = (
        Conversation.objects.prefetch_related("participants")
        .filter(id=conv_id, school_id=user.school_id, participants__user=user)
        .first()
    )
    if not conv:
        return None, None

    parts = list(conv.participants.all())
    other = next((p for p in parts if p.user_id != user.id), None)
    other_id_str = str(other.user_id) if other else None

    with transaction.atomic():
        msg = Message.objects.create(
            school_id=user.school_id,
            conversation=conv,
            sender=user,
            sender_role=user.role,
            sender_name=user.name,
            text=text[:2000],
        )
        conv.last_message = msg.text
        conv.last_message_at = timezone.now()
        conv.last_sender_id = user.id
        conv.save(update_fields=["last_message", "last_message_at", "last_sender_id"])
        if other and not other_online_check(other_id_str):
            ConversationParticipant.objects.filter(pk=other.pk).update(unread=F("unread") + 1)

    payload = {
        "id": str(msg.id),
        "_id": str(msg.id),
        "conversationId": str(conv.id),
        "sender": str(user.id),
        "senderRole": user.role,
        "senderName": user.name,
        "text": msg.text,
        "read": False,
        "createdAt": msg.created_at.isoformat(),
    }
    return payload, other_id_str


@sync_to_async(thread_sensitive=False)
def _mark_conversation_read(user, conv_id: str):
    from apps.communication.models import ConversationParticipant, Message

    Message.objects.filter(conversation_id=conv_id, read=False).exclude(sender=user).update(
        read=True, read_at=timezone.now()
    )
    ConversationParticipant.objects.filter(conversation_id=conv_id, user=user).update(unread=0)


async def chat_websocket_app(scope, receive, send):
    query = parse_qs(scope.get("query_string", b"").decode("utf-8"))
    token = (query.get("token") or [""])[0]
    user = await _authenticate_token(token)

    # Wait for websocket.connect before accepting or closing
    first_msg = await receive()
    if first_msg["type"] != "websocket.connect":
        return

    if not user or not user.school_id:
        await send({"type": "websocket.close", "code": 4001})
        return

    await send({"type": "websocket.accept"})

    user_id = str(user.id)
    school_id = str(user.school_id)
    conn_id = id(send)

    async def send_text(text_payload: str):
        await send({"type": "websocket.send", "text": text_payload})

    async def send_event(event: str, data: dict, ack_id: str | None = None):
        obj = {"event": event, "data": data}
        if ack_id:
            obj["ackId"] = ack_id
        await send_text(json.dumps(obj))

    hub.join(f"school:{school_id}", send_text)
    hub.join(f"user:{user_id}", send_text)
    if hub.mark_online(user_id, conn_id):
        await hub.broadcast(f"school:{school_id}", "user:online", {"userId": user_id})

    try:
        while True:
            message = await receive()
            if message["type"] == "websocket.disconnect":
                break
            if message["type"] != "websocket.receive":
                continue

            raw = message.get("text")
            if not raw:
                continue
            try:
                pkt = json.loads(raw)
            except ValueError:
                continue

            ev = pkt.get("event")
            data = pkt.get("data") or {}
            ack_id = pkt.get("ackId")

            if ev == "chat:join":
                conv_id = str(data.get("conversationId") or "")
                if conv_id and await _can_join_conversation(conv_id, user.id):
                    hub.join(f"conv:{conv_id}", send_text)
                    await send_event("chat:joined", {"conversationId": conv_id})
                else:
                    await send_event("error", {"message": "Conversation not found"})

            elif ev == "chat:leave":
                conv_id = str(data.get("conversationId") or "")
                if conv_id:
                    hub.leave(f"conv:{conv_id}", send_text)

            elif ev == "chat:send":
                conv_id = str(data.get("conversationId") or "")
                text = (data.get("text") or "").strip()
                if not text:
                    if ack_id:
                        await send_event("chat:ack", {"success": False, "error": "Empty message"}, ack_id)
                    continue
                payload, other_id = await _persist_message(user, conv_id, text, hub.is_online)
                if not payload:
                    if ack_id:
                        await send_event("chat:ack", {"success": False, "error": "Conversation not found"}, ack_id)
                    continue

                await hub.broadcast(f"conv:{conv_id}", "chat:message", payload)
                if other_id:
                    await hub.broadcast(
                        f"user:{other_id}",
                        "chat:notification",
                        {
                            "conversationId": conv_id,
                            "fromUserId": user_id,
                            "from": user.name,
                            "fromRole": user.role,
                            "text": payload["text"],
                            "time": payload["createdAt"],
                        },
                    )
                if ack_id:
                    await send_event("chat:ack", {"success": True, "message": payload}, ack_id)

            elif ev == "chat:typing":
                conv_id = str(data.get("conversationId") or "")
                if conv_id:
                    await hub.broadcast(
                        f"conv:{conv_id}",
                        "chat:typing",
                        {"conversationId": conv_id, "userId": user_id, "name": user.name},
                        exclude=send_text,
                    )

            elif ev == "chat:stopTyping":
                conv_id = str(data.get("conversationId") or "")
                if conv_id:
                    await hub.broadcast(
                        f"conv:{conv_id}",
                        "chat:stopTyping",
                        {"conversationId": conv_id, "userId": user_id},
                        exclude=send_text,
                    )

            elif ev == "chat:markRead":
                conv_id = str(data.get("conversationId") or "")
                if conv_id:
                    await _mark_conversation_read(user, conv_id)
                    await hub.broadcast(
                        f"conv:{conv_id}", "chat:read", {"conversationId": conv_id, "readBy": user_id}
                    )
    finally:
        hub.leave_all(send_text)
        if hub.mark_offline(user_id, conn_id):
            await hub.broadcast(f"school:{school_id}", "user:offline", {"userId": user_id})
