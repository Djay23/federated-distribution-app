import os
import sys

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
application = get_wsgi_application()

from social.models import Author

def check_profiles():
    authors = Author.objects.all()
    for a in authors:
        print(f'Author: {a.display_name}, FQID: {a.fqid}, Local: {a.is_local}, Profile: {a.profile_image}, Host: {a.host}')

if __name__ == '__main__':
    check_profiles()
