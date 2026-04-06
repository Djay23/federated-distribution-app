from rest_framework import serializers

from ..models import EntryLike
from .author import AuthorSummarySerializer


class EntryLikeSerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()
    id = serializers.URLField(source="fqid", read_only=True)
    author = AuthorSummarySerializer(read_only=True)
    object = serializers.URLField(source="entry.fqid", read_only=True)
    published = serializers.DateTimeField(source="created_at", read_only=True)

    class Meta:
        model = EntryLike
        fields = ["type", "id", "author", "object", "published"]

    def get_type(self, obj):
        return "like"
 