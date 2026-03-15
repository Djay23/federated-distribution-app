from rest_framework import serializers

from ..models import Comment
from .author import AuthorSummarySerializer


class CommentSerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()
    id = serializers.URLField(source="fqid", read_only=True)
    author = AuthorSummarySerializer(read_only=True)
    post = serializers.URLField(source="entry.fqid", read_only=True)
    contentType = serializers.CharField(source="content_type")
    published = serializers.DateTimeField(source="created_at", read_only=True)

    likes_count = serializers.IntegerField(source='likes.count', read_only=True)

    class Meta:
        model = Comment
        fields = [
            "type",
            "id",
            "author",
            "post",
            "content",
            "contentType",
            "published",
            "likes_count"
        ]

    def get_type(self, obj):
        return "comment"


class CommentCreateSerializer(serializers.ModelSerializer):
    contentType = serializers.CharField(source="content_type", required=False)

    class Meta:
        model = Comment
        fields = ["content", "contentType"]
