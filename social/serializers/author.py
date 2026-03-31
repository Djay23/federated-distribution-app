from rest_framework import serializers

from ..models import Author


class AuthorSerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()
    id = serializers.URLField(source="fqid", read_only=True)
    url = serializers.URLField(source="fqid", read_only=True)
    displayName = serializers.CharField(source="display_name")
    description = serializers.CharField(required=False, allow_blank=True)
    profileImage = serializers.URLField(source="profile_image", required=False, allow_blank=True)
    host = serializers.SerializerMethodField()
    web = serializers.SerializerMethodField()
    serial = serializers.SerializerMethodField()

    class Meta:
        model = Author
        fields = [
            "type",
            "id",
            "serial",
            "url",
            "host",
            "displayName",
            "description",
            "github",
            "profileImage",
            "web"
        ]

    def get_type(self, obj):
        return "author"
    
    def get_host(self, obj):
        fqid = obj.fqid or ""
        if "/api/authors/" in fqid:
            return fqid[:fqid.index("/api/authors/")] + "/api/"
        return obj.host
    
    def get_web(self, obj):
        fqid = obj.fqid or ""

        web = fqid.replace("/api/authors/", "/authors/", 1)
        if not web.endswith("/"):
            web += "/"
        return web

    def get_serial(self, obj):
        fqid = obj.fqid or ""
        return fqid.rstrip("/").split("/")[-1]

class AuthorSummarySerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()
    id = serializers.URLField(source="fqid", read_only=True)
    displayName = serializers.CharField(source="display_name")
    description = serializers.CharField(required=False, allow_blank=True)
    profileImage = serializers.URLField(source="profile_image", required=False, allow_blank=True)
    host = serializers.SerializerMethodField()
    web = serializers.SerializerMethodField()
    serial = serializers.SerializerMethodField()


    class Meta:
        model = Author
        fields = ["type", "id", "serial", "host", "displayName", "description", "profileImage", "web"]

    def get_type(self, obj):
        return "author"
    
    def get_host(self, obj):
        fqid = obj.fqid or ""
        if "/api/authors/" in fqid:
            return fqid[:fqid.index("/api/authors/")] + "/api/"
        return obj.host
    
    def get_web(self, obj):
        fqid = obj.fqid or ""
        web = fqid.replace("/api/authors/", "/authors/", 1)
        if not web.endswith("/"):
            web += "/"
        return web

    def get_serial(self, obj):
        fqid = obj.fqid or ""
        return fqid.rstrip("/").split("/")[-1]
