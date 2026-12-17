from rest_framework import serializers


class MongoCompatSerializer(serializers.ModelSerializer):
    """Base serializer that exposes `_id` alongside `id`, `createdAt`, and `updatedAt`."""

    _id = serializers.UUIDField(source="id", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)
