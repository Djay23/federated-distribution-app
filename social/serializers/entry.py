from rest_framework import serializers

from ..models import Entry
from .author import AuthorSummarySerializer


class EntrySerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()
    id = serializers.URLField(source="fqid", read_only=True)
    author = AuthorSummarySerializer(read_only=True)
    contentType = serializers.CharField(source="content_type")
    published = serializers.DateTimeField(source="published_at", read_only=True)
    visibility = serializers.SerializerMethodField()
    imageUrl = serializers.URLField(source="image", read_only=True, allow_null=True)

    class Meta:
        model = Entry
        fields = [
            "type",
            "id",
            "title",
            "content",
            "contentType",
            "image",
            "imageUrl",
            "author",
            "visibility",
            "published",
        ]

    def get_type(self, obj):
        return "post"

    def get_visibility(self, obj):
        if obj.visibility == "FRIENDS_ONLY":
            return "FRIENDS"
        return obj.visibility

class EntryCreateSerializer(serializers.ModelSerializer):
    contentType = serializers.CharField(source="content_type", required=False)
    image = serializers.URLField(required=False, allow_blank=True)

    class Meta:
        model = Entry
        fields = ["title", "content", "contentType", "image", "visibility"]
