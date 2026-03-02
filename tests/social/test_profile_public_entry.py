import uuid
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
import datetime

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