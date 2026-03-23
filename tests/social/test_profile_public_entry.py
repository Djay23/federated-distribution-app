import uuid
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
import datetime
from rest_framework.test import APIClient
from rest_framework import status

from social.models import Author, Entry, EntryVisibility


class ProfilePublicEntriesTests(TestCase):
    """US 6: As an author, I want my profile page to show my public entries 
    (most recent first), so they can decide if they want to follow me."""

    def setUp(self):
        """Set up test data"""
        self.user_alice = User.objects.create_user(username="alice", password="pass123")
        self.user_bob = User.objects.create_user(username="bob", password="pass123")
        
        self.alice = Author.objects.get(user=self.user_alice)
        self.alice.display_name = "Alice"
        self.alice.is_local = True
        self.alice.save()
        
        self.bob = Author.objects.get(user=self.user_bob)
        self.bob.display_name = "Bob"
        self.bob.is_local = True
        self.bob.save()

    def test_profile_shows_only_public_entries(self):
        """Verify profile page shows only public entries, not friends-only or unlisted"""
        
        # Create entries with different visibilities
        Entry.objects.create(
            author=self.alice,
            title="Public Post",
            content="This is public",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        Entry.objects.create(
            author=self.alice,
            title="Friends Only Post",
            content="This is for friends",
            visibility=EntryVisibility.FRIENDS_ONLY,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        Entry.objects.create(
            author=self.alice,
            title="Unlisted Post",
            content="This is unlisted",
            visibility=EntryVisibility.UNLISTED,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # Bob views Alice's profile
        self.client.force_login(self.user_bob)
        response = self.client.get(
            reverse("public-author-profile-page", kwargs={"author_id": self.alice.id})
        )
        
        self.assertEqual(response.status_code, 200)
        
        # Get entries from context
        entries = response.context.get('entries', [])
        entry_titles = [e.title for e in entries]
        
        # Should only see public post
        self.assertIn("Public Post", entry_titles)
        self.assertNotIn("Friends Only Post", entry_titles)
        self.assertNotIn("Unlisted Post", entry_titles)
        self.assertEqual(len(entry_titles), 1)

    def test_profile_shows_public_entries_most_recent_first(self):
        """Verify public entries are ordered with newest first"""
        
        # Create entries with different published dates
        old_date = timezone.now() - datetime.timedelta(days=5)
        middle_date = timezone.now() - datetime.timedelta(days=2)
        new_date = timezone.now() - datetime.timedelta(hours=1)
        
        Entry.objects.create(
            author=self.alice,
            title="Oldest Post",
            content="This is the oldest",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}",
            published_at=old_date
        )
        
        Entry.objects.create(
            author=self.alice,
            title="Middle Post",
            content="This is in the middle",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}",
            published_at=middle_date
        )
        
        Entry.objects.create(
            author=self.alice,
            title="Newest Post",
            content="This is the newest",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}",
            published_at=new_date
        )
        
        # Bob views Alice's profile
        self.client.force_login(self.user_bob)
        response = self.client.get(
            reverse("public-author-profile-page", kwargs={"author_id": self.alice.id})
        )
        
        self.assertEqual(response.status_code, 200)
        
        # Get entries from context
        entries = response.context.get('entries', [])
        entry_titles = [e.title for e in entries]
        
        # Test that public entries appear in correct order (newest first)
        self.assertEqual(entry_titles[0], "Newest Post")
        self.assertEqual(entry_titles[1], "Middle Post")
        self.assertEqual(entry_titles[2], "Oldest Post")

    def test_owner_sees_all_their_own_entries(self):
        """Verify author can see all their own entries (including non-public) on their profile"""
        
        # Create entries with different visibilities
        Entry.objects.create(
            author=self.alice,
            title="My Public Post",
            content="Public",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        Entry.objects.create(
            author=self.alice,
            title="My Friends Only Post",
            content="Friends only",
            visibility=EntryVisibility.FRIENDS_ONLY,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        Entry.objects.create(
            author=self.alice,
            title="My Unlisted Post",
            content="Unlisted",
            visibility=EntryVisibility.UNLISTED,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # Alice views her own profile
        self.client.force_login(self.user_alice)
        response = self.client.get(
            reverse("public-author-profile-page", kwargs={"author_id": self.alice.id})
        )
        
        self.assertEqual(response.status_code, 200)
        
        # Get entries from context
        entries = response.context.get('entries', [])
        entry_titles = [e.title for e in entries]
        
        # Should see all posts
        self.assertIn("My Public Post", entry_titles)
        self.assertIn("My Friends Only Post", entry_titles)
        self.assertIn("My Unlisted Post", entry_titles)
        self.assertEqual(len(entry_titles), 3)

    def test_profile_excludes_deleted_entries(self):
        """Verify deleted entries do not appear on profile"""
        
        # Create a public entry
        serial = uuid.uuid4().hex
        entry = Entry.objects.create(
            author=self.alice,
            title="To Be Deleted",
            content="Will be deleted",
            visibility=EntryVisibility.PUBLIC,
            serial=serial,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{serial}"
        )
        
        # Soft delete it
        entry.soft_delete()
        
        # Bob views Alice's profile
        self.client.force_login(self.user_bob)
        response = self.client.get(
            reverse("public-author-profile-page", kwargs={"author_id": self.alice.id})
        )
        
        self.assertEqual(response.status_code, 200)
        
        # Get entries from context
        entries = response.context.get('entries', [])
        entry_titles = [e.title for e in entries]
        
        self.assertNotIn("To Be Deleted", entry_titles)
        self.assertEqual(len(entry_titles), 0)

class ProfilePublicEntriesAPITests(TestCase):
    """API tests for US 6"""
    
    def setUp(self):
        """Set up test data for API tests"""
        # Create API client
        self.api_client = APIClient()
        
        # Create users
        self.user_alice = User.objects.create_user(username="alice", password="pass123")
        self.user_bob = User.objects.create_user(username="bob", password="pass123")
        
        self.alice = Author.objects.get(user=self.user_alice)
        self.alice.display_name = "Alice"
        self.alice.is_local = True
        self.alice.save()
        
        self.bob = Author.objects.get(user=self.user_bob)
        self.bob.display_name = "Bob"
        self.bob.is_local = True
        self.bob.save()
        
        # API endpoint
        self.api_url = f"/api/authors/{self.alice.id}/posts/"

    def test_api_returns_only_public_entries_for_other_user(self):
        """Verify endpoint returns only public entries for non-owner"""
        # Create entries with different visibilities
        Entry.objects.create(
            author=self.alice,
            title="Public Post",
            content="This is public",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        Entry.objects.create(
            author=self.alice,
            title="Friends Only Post",
            content="This is for friends",
            visibility=EntryVisibility.FRIENDS_ONLY,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # Bob (non-owner) requests the API
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(self.api_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        entry_titles = [e['title'] for e in entries]
        
        self.assertIn("Public Post", entry_titles)
        self.assertNotIn("Friends Only Post", entry_titles)
        self.assertEqual(len(entry_titles), 1)

    def test_api_returns_all_entries_for_owner(self):
        """Verify endpoint returns all entries for the author themselves"""
        
        # Create entries with different visibilities
        Entry.objects.create(
            author=self.alice,
            title="My Public Post",
            content="Public",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        Entry.objects.create(
            author=self.alice,
            title="My Friends Only Post",
            content="Friends only",
            visibility=EntryVisibility.FRIENDS_ONLY,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # Alice (owner) requests the API
        self.api_client.force_authenticate(user=self.user_alice)
        response = self.api_client.get(self.api_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        entry_titles = [e['title'] for e in entries]
        
        self.assertIn("My Public Post", entry_titles)
        self.assertIn("My Friends Only Post", entry_titles)
        self.assertEqual(len(entry_titles), 2)

    def test_api_returns_entries_most_recent_first(self):
        """Verify entries are ordered with newest first"""
        
        # Create entries with different published dates
        old_date = timezone.now() - datetime.timedelta(days=5)
        middle_date = timezone.now() - datetime.timedelta(days=2)
        new_date = timezone.now() - datetime.timedelta(hours=1)
        
        Entry.objects.create(
            author=self.alice,
            title="Oldest Post",
            content="This is the oldest",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}",
            published_at=old_date
        )
        
        Entry.objects.create(
            author=self.alice,
            title="Middle Post",
            content="This is in the middle",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}",
            published_at=middle_date
        )
        
        Entry.objects.create(
            author=self.alice,
            title="Newest Post",
            content="This is the newest",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}",
            published_at=new_date
        )
        
        # Bob requests the API
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(self.api_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        entry_titles = [e['title'] for e in entries]
        
        # Verify order (newest first)
        self.assertEqual(entry_titles[0], "Newest Post")
        self.assertEqual(entry_titles[1], "Middle Post")
        self.assertEqual(entry_titles[2], "Oldest Post")

    def test_api_excludes_deleted_entries(self):
        """Verify deleted entries are not returned"""
        
        # Create a public entry
        serial = uuid.uuid4().hex
        entry = Entry.objects.create(
            author=self.alice,
            title="To Be Deleted",
            content="Will be deleted",
            visibility=EntryVisibility.PUBLIC,
            serial=serial,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{serial}"
        )
        
        # Create another public entry that stays
        Entry.objects.create(
            author=self.alice,
            title="Kept Post",
            content="This stays",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # Soft delete one entry
        entry.soft_delete()
        
        # Bob requests the API
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(self.api_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        entry_titles = [e['title'] for e in entries]
        
        self.assertIn("Kept Post", entry_titles)
        self.assertNotIn("To Be Deleted", entry_titles)
        self.assertEqual(len(entry_titles), 1)
    '''
    def test_api_unauthenticated_access(self):
        """Verify unauthenticated users can still access public entries"""
        
        Entry.objects.create(
            author=self.alice,
            title="Public API Post",
            content="Everyone sees this",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # No authentication
        response = self.api_client.get(self.api_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        self.assertIn("Public API Post", [e['title'] for e in entries])
    '''
    def test_api_returns_404_for_nonexistent_author(self):
        """Verify 404 is returned for invalid author ID"""
        
        invalid_url = f"/api/authors/{uuid.uuid4()}/posts/"
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(invalid_url)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)