from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from social.models import Author

class Command(BaseCommand):
    help = 'Backfills Author profiles for any existing Users that do not have one.'

    def handle(self, *args, **options):
        users = User.objects.all()
        created_count = 0
        
        for user in users:
            # Safely get_or_create an Author profile for every user
            author, created = Author.objects.get_or_create(
                user=user,
                defaults={'display_name': user.username}
            )
            if created:
                created_count += 1
                
        self.stdout.write(self.style.SUCCESS(f'Successfully backfilled {created_count} Author profiles!'))
