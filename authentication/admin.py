from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from social.models import Author

@admin.action(description="Approve selected users (activate + create Author)")
def approve_users(modeladmin, request, queryset):
    for user in queryset:
        #activate the user
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active"])

        #once user is approved author is created  
        Author.objects.get_or_create(
            user=user,
            defaults={
                "display_name": f"{user.first_name} {user.last_name}".strip() or user.username,
                "is_local": True,
            }
        )

class UserAdmin(DjangoUserAdmin):
    actions = [approve_users]
    list_display = ("username", "email", "is_active", "is_staff", "is_superuser", "date_joined")
    list_filter = ("is_active", "is_staff", "is_superuser")

admin.site.unregister(User)
admin.site.register(User, UserAdmin)