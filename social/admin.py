from django.contrib import admin
from .models import Author, Entry, FollowRequest, Comment, Node

# Register your models here.
admin.site.register(Author)
admin.site.register(Entry)
admin.site.register(FollowRequest)
admin.site.register(Comment)

#Manage node information through filtering
@admin.register(Node)
class NodeAdmin(admin.ModelAdmin):
    list_display = ['display_name', 'host', 'is_active', 'is_approved', 'created_at']
    list_editable = ['is_active'] #disable and enable node interfaces
    list_filter = ['is_active', 'is_approved']
    search_fields = ['display_name', 'host']