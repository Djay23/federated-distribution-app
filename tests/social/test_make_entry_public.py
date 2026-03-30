import uuid
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
import datetime

from social.models import Author, Entry, EntryVisibility


class PublicEntriesAPITests(TestCase):
    """
    API Tests for US 3: As an author, I want to be able to make my entries "public",
    so that everyone can see them.
    """

    def setUp(self):
        """Set up test data"""
        # Create API client
        self.api_client = APIClient()
        
        # Create users
        self.user_alice = User.objects.create_user(username="alice", password="pass123")
        self.user_bob = User.objects.create_user(username="bob", password="pass123")
        self.user_charlie = User.objects.create_user(username="charlie", password="pass123")
        
        # Get authors
        self.alice = Author.objects.get(user=self.user_alice)
        self.alice.display_name = "Alice"
        self.alice.is_local = True
        self.alice.save()
        
        self.bob = Author.objects.get(user=self.user_bob)
        self.bob.display_name = "Bob"
        self.bob.is_local = True
        self.bob.save()
        
        self.charlie = Author.objects.get(user=self.user_charlie)
        self.charlie.display_name = "Charlie"
        self.charlie.is_local = True
        self.charlie.save()
        
        # Create a public entry by Alice
        self.public_entry = Entry.objects.create(
            author=self.alice,
            title="Public Post",
            content="Everyone can see this",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # Create a friends-only entry for comparison
        self.friends_entry = Entry.objects.create(
            author=self.alice,
            title="Friends Only Post",
            content="Only friends can see this",
            visibility=EntryVisibility.FRIENDS_ONLY,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # API endpoints
        self.author_posts_url = f"/api/authors/{self.alice.id}/posts/"
        self.entry_detail_url = f"/api/authors/{self.alice.id}/posts/{self.public_entry.serial}/"

    def test_api_owner_can_see_public_entry_in_list(self):
        """owner should see public entry in their post list"""
        
        self.api_client.force_authenticate(user=self.user_alice)
        response = self.api_client.get(self.author_posts_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        entry_titles = [e['title'] for e in entries]
        
        self.assertIn("Public Post", entry_titles)
        self.assertIn("Friends Only Post", entry_titles)
        self.assertEqual(len(entry_titles), 2)

    def test_api_owner_can_view_public_entry_detail(self):
        """owner should be able to view their own public entry detail"""
        
        self.api_client.force_authenticate(user=self.user_alice)
        response = self.api_client.get(self.entry_detail_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], "Public Post")
        self.assertEqual(response.data['visibility'], "PUBLIC")

    def test_api_authenticated_user_can_see_public_entry_in_list(self):
        """any authenticated user should see public entry in author's post list"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(self.author_posts_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        entry_titles = [e['title'] for e in entries]
        
        # Bob should see public post but NOT friends-only
        self.assertIn("Public Post", entry_titles)
        self.assertNotIn("Friends Only Post", entry_titles)
        self.assertEqual(len(entry_titles), 1)

    def test_api_authenticated_user_can_view_public_entry_detail(self):
        """any authenticated user should be able to view public entry detail"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(self.entry_detail_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], "Public Post")

    def test_api_unauthenticated_user_cant_see_public_entry_in_list(self):
        """unauthenticated users shouldnt see public entry in author's post list"""
        
        # No authentication
        response = self.api_client.get(self.author_posts_url)
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        entry_titles = [e['title'] for e in entries]
        
        # Unauthenticated user should see public post but NOT friends-only
        self.assertIn("Public Post", entry_titles)
        self.assertNotIn("Friends Only Post", entry_titles)
        self.assertEqual(len(entry_titles), 1)

    def test_api_unauthenticated_user_cant_view_public_entry_detail(self):
        """unauthenticated users should be able to view public entry detail"""
        
        # No authentication
        response = self.api_client.get(self.entry_detail_url)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['title'], "Public Post")

    def test_api_owner_can_create_public_entry(self):
        """owner should be able to create a public entry"""
        
        self.api_client.force_authenticate(user=self.user_alice)
        
        new_entry_data = {
            "title": "New Public Post",
            "content": "Created via API",
            "contentType": "text/plain",
            "visibility": EntryVisibility.PUBLIC
        }
        
        response = self.api_client.post(self.author_posts_url, new_entry_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], "New Public Post")
        self.assertEqual(response.data['visibility'], "PUBLIC")
        
        # Verify it was created in database
        self.assertTrue(Entry.objects.filter(
            author=self.alice,
            title="New Public Post",
            visibility=EntryVisibility.PUBLIC
        ).exists())

    def test_api_non_owner_cannot_create_public_entry_for_other(self):
        """non-owner should not be able to create public entry for another author"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        
        new_entry_data = {
            "title": "Hacked Post",
            "content": "Should not be created",
            "contentType": "text/plain",
            "visibility": EntryVisibility.PUBLIC
        }
        
        response = self.api_client.post(self.author_posts_url, new_entry_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # Verify it was not created
        self.assertFalse(Entry.objects.filter(title="Hacked Post").exists())

    def test_api_unauthenticated_user_cannot_create_public_entry(self):
        """unauthenticated users should not be able to create public entry"""
        
        # No authentication
        new_entry_data = {
            "title": "Unauth Post",
            "content": "Should not be created",
            "contentType": "text/plain",
            "visibility": EntryVisibility.PUBLIC
        }
        
        response = self.api_client.post(self.author_posts_url, new_entry_data, format='json')
        
        # Should be 401 Unauthorized or 403 Forbidden
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])
        
        # Verify it was not created
        self.assertFalse(Entry.objects.filter(title="Unauth Post").exists())


    def test_api_owner_can_update_public_entry(self):
        """owner should be able to update their public entry"""
        
        self.api_client.force_authenticate(user=self.user_alice)
        
        update_data = {
            "title": "Updated Public Post",
            "content": "Updated content",
            "contentType": "text/plain",
            "visibility": EntryVisibility.PUBLIC
        }
        
        response = self.api_client.put(self.entry_detail_url, update_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], "Updated Public Post")
        
        # Refresh from database
        self.public_entry.refresh_from_db()
        self.assertEqual(self.public_entry.title, "Updated Public Post")

    def test_api_non_owner_cannot_update_public_entry(self):
        """non-owner should NOT be able to update public entry"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        
        update_data = {
            "title": "Hacked Update",
            "content": "Should not work",
            "contentType": "text/plain",
            "visibility": EntryVisibility.PUBLIC
        }
        
        response = self.api_client.put(self.entry_detail_url, update_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # Refresh from database to verify no changes
        self.public_entry.refresh_from_db()
        self.assertEqual(self.public_entry.title, "Public Post")

    def test_api_owner_can_delete_public_entry(self):
        """owner should be able to delete their public entry"""
        
        self.api_client.force_authenticate(user=self.user_alice)
        
        response = self.api_client.delete(self.entry_detail_url)
        
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        
        # Verify entry is soft-deleted
        self.public_entry.refresh_from_db()
        self.assertEqual(self.public_entry.visibility, EntryVisibility.DELETED)

    def test_api_non_owner_cannot_delete_public_entry(self):
        """non-owner should NOT be able to delete public entry"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        
        response = self.api_client.delete(self.entry_detail_url)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # Verify entry still exists and is not deleted
        self.public_entry.refresh_from_db()
        self.assertEqual(self.public_entry.visibility, EntryVisibility.PUBLIC)

    # ===== PUBLIC ENTRY ORDERING TESTS =====

    def test_api_public_entries_ordered_by_most_recent_first(self):
        """public entries should be ordered with newest first"""
        
        # Create entries with OLDER dates (before the setUp entry)
        old_date = timezone.now() - datetime.timedelta(days=5)
        middle_date = timezone.now() - datetime.timedelta(days=2)
        new_date = timezone.now() - datetime.timedelta(hours=1)
        
        Entry.objects.create(
            author=self.alice,
            title="Oldest Public Post",
            content="This is the oldest",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}",
            published_at=old_date
        )
        
        Entry.objects.create(
            author=self.alice,
            title="Middle Public Post",
            content="This is in the middle",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}",
            published_at=middle_date
        )
        
        Entry.objects.create(
            author=self.alice,
            title="Newest Public Post",
            content="This is the newest",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}",
            published_at=new_date
        )
        
        # Bob requests the API
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(self.author_posts_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        # Should see all public entries (3 new + 1 from setUp = 4)
        self.assertEqual(len(entries), 4)
        
        # The entry from setUp is actually the newest because it was created last
        # So order should be: Public Post (newest), Newest Public Post, Middle Public Post, Oldest Public Post
        self.assertEqual(entries[0]['title'], "Public Post")
        self.assertEqual(entries[1]['title'], "Newest Public Post")
        self.assertEqual(entries[2]['title'], "Middle Public Post")
        self.assertEqual(entries[3]['title'], "Oldest Public Post")

    # ===== PUBLIC ENTRY EDGE CASES =====

    def test_api_public_entry_has_correct_visibility_field(self):
        """public entry should have visibility=PUBLIC in response"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(self.entry_detail_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['visibility'], "PUBLIC")

    def test_api_public_entry_includes_all_required_fields(self):
        """public entry response should include all required fields"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(self.entry_detail_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Check required fields based on your actual API response
        required_fields = ['title', 'content', 'contentType', 'visibility', 'published', 'author', 'id']
        
        for field in required_fields:
            with self.subTest(field=field):
                self.assertIn(field, response.data)
        
        # Verify 'serial' is NOT in the response (since your API doesn't include it)
        self.assertNotIn('serial', response.data)

    def test_api_public_entry_not_returned_for_wrong_author(self):
        """requesting public entry with wrong author ID should 404"""
        
        wrong_url = f"/api/authors/{self.bob.id}/posts/{self.public_entry.serial}/"
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(wrong_url)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_api_public_entry_returns_404_for_nonexistent_serial(self):
        """requesting public entry with wrong serial should 404"""
        
        wrong_url = f"/api/authors/{self.alice.id}/posts/nonexistent-serial/"
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(wrong_url)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    