from rest_framework import serializers

from ..models import FollowRequest
from .author import AuthorSummarySerializer


class FollowRequestSerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()
    id = serializers.URLField(source="fqid", read_only=True)
    actor = AuthorSummarySerializer(read_only=True)
    object = AuthorSummarySerializer(read_only=True)
    summary = serializers.CharField(source="msg_summary", read_only=True)

    class Meta:
        model = FollowRequest
        fields = ["type", "id", "summary", "actor", "object", "status"]

    def get_type(self, obj):
        return "Follow"
