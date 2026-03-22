from rest_framework import serializers
from ..models import CommentLike

class CommentLikeSerializer(serializers.ModelSerializer):
    type = serializers.CharField(default='like', read_only=True)
    id = serializers.URLField(source='fqid', read_only=True)
    author = serializers.SerializerMethodField()
    published = serializers.DateTimeField(source='created_at', read_only=True)
    object = serializers.URLField(source='comment.fqid', read_only=True)
    
    class Meta:
        model = CommentLike
        fields = ['type', 'id', 'author', 'published', 'object']
    
    def get_author(self, obj):
        """Return author with displayName"""
        return {
            'type': 'author',
            'id': obj.author.fqid,
            'host': obj.author.host,
            'displayName': obj.author.display_name,
            'url': obj.author.web,
            'profileImage': obj.author.profile_image
        }