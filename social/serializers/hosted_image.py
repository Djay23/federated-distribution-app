from rest_framework import serializers
from social.models import HostedImage

class HostedImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = HostedImage
        fields = ["id", "url", "content_type", "created_at"]

    def get_url(self, obj):
        request = self.context.get("request")
        if request is not None and obj.file:
            return request.build_absolute_uri(obj.file.url)
        return obj.file.url if obj.file else ""
