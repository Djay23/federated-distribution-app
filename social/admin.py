from django.contrib import admin
from .models import Author, Entry, FollowRequest, Comment

# Register your models here.
admin.site.register(Author)
admin.site.register(Entry)
admin.site.register(FollowRequest)
admin.site.register(Comment)