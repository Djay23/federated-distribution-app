from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import Author

@receiver(post_save, sender=User)
def create_author_profile(sender, instance, created, **kwargs):
    """
    Whenever a new User is created, automatically generate an
    associated Author profile via get_or_create to keep it idempotent.
    """
    if created:
        Author.objects.get_or_create(
            user=instance,
            defaults={'display_name': instance.username}
        )
