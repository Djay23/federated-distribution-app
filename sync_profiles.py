import os
import sys

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'social_distribution.settings')
application = get_wsgi_application()

from social.models import Author
from social.federation import make_authenticated_request

def update_profiles():
    remote_authors = Author.objects.filter(is_local=False)
    updated = 0
    
    for author in remote_authors:
        try:
            print(f"Fetching {author.fqid}...")
            response = make_authenticated_request("GET", author.fqid, timeout=10)
            if response.status_code == 200:
                data = response.json()
                profile_img = data.get("profileImage") or data.get("profile_image")
                
                if profile_img:
                    print(f"Found profile image for {author.display_name}: {profile_img}")
                    author.profile_image = profile_img
                    author.save(update_fields=['profile_image'])
                    updated += 1
                else:
                    print(f"No image returned for {author.display_name}")
            else:
                print(f"Failed to fetch {author.display_name}, code: {response.status_code}")
                
        except Exception as e:
            print(f"Error for {author.display_name}: {e}")
            
    print(f"Updated {updated} remote authors.")

if __name__ == '__main__':
    update_profiles()
