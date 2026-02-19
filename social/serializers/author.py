from rest_framework import serializers

from ..models import Author


class AuthorSerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()
    id = serializers.URLField(source="fqid", read_only=True)
    url = serializers.URLField(source="fqid", read_only=True)
    displayName = serializers.CharField(source="display_name")
    description = serializers.CharField(required=False, allow_blank=True)
    profileImage = serializers.URLField(source="profile_image", required=False, allow_blank=True)
    page = serializers.URLField(source="web", read_only=True)

    class Meta:
        model = Author
        fields = [
            "type",
            "id",
            "url",
            "host",
            "displayName",
            "description",
            "github",
            "profileImage",
            "page",
        ]

    def get_type(self, obj):
        return "author"


class AuthorSummarySerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()
    id = serializers.URLField(source="fqid", read_only=True)
    displayName = serializers.CharField(source="display_name")
    description = serializers.CharField(required=False, allow_blank=True)
    profileImage = serializers.URLField(source="profile_image", required=False, allow_blank=True)
    page = serializers.URLField(source="web", read_only=True)

    class Meta:
        model = Author
        fields = ["type", "id", "host", "displayName", "description", "profileImage", "page"]

    def get_type(self, obj):
        return "author"
