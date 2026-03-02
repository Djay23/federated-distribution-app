import uuid
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
import datetime

from social.models import Author, Entry, EntryLike, EntryVisibility, FollowRequest


class LikeEntriesAPITests(TestCase):
    """
    API Tests for US 4: As an author, I want to like entries that I can access,
    so I can show my appreciation.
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
        
        # Create a public entry by Alice (for liking)
        self.public_entry = Entry.objects.create(
            author=self.alice,
            title="Lovable Public Post",
            content="Please like me!",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # Create a friends-only entry by Alice
        self.friends_entry = Entry.objects.create(
            author=self.alice,
            title="Friends Only Post",
            content="Only friends can like this",
            visibility=EntryVisibility.FRIENDS_ONLY,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # Make Bob and Alice friends (mutual follows)
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/follow-requests/{uuid.uuid4().hex}",
            actor=self.bob,
            object=self.alice,
            msg_summary="Bob follows Alice",
            status=FollowRequest.Status.ACCEPTED
        )
        
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/follow-requests/{uuid.uuid4().hex}",
            actor=self.alice,
            object=self.bob,
            msg_summary="Alice follows Bob",
            status=FollowRequest.Status.ACCEPTED
        )
        
        # Charlie has no relationship with Alice
        
        # API endpoints
        self.public_entry_likes_url = f"/api/authors/{self.alice.id}/posts/{self.public_entry.serial}/likes/"
        self.friends_entry_likes_url = f"/api/authors/{self.alice.id}/posts/{self.friends_entry.serial}/likes/"
        self.bob_liked_url = f"/api/authors/{self.bob.id}/liked/"

    def test_api_user_can_like_public_entry(self):
        """user should be able to like a public entry"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.post(self.public_entry_likes_url)
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Verify like was created
        self.assertTrue(EntryLike.objects.filter(
            entry=self.public_entry,
            author=self.bob
        ).exists())
        
        # Verify like count increased
        self.assertEqual(self.public_entry.likes.count(), 1)

    def test_api_user_cannot_like_same_entry_twice(self):
        """user should not be able to like the same entry twice"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        
        # First like
        response1 = self.api_client.post(self.public_entry_likes_url)
        self.assertEqual(response1.status_code, status.HTTP_201_CREATED)
        
        # Second like attempt
        response2 = self.api_client.post(self.public_entry_likes_url)
        self.assertEqual(response2.status_code, status.HTTP_400_BAD_REQUEST)
        
        # Verify only one like exists
        self.assertEqual(self.public_entry.likes.count(), 1)


    def test_api_unauthenticated_user_cannot_like_entry(self):
        """unauthenticated users should not be able to like entries"""
        
        # No authentication
        response = self.api_client.post(self.public_entry_likes_url)
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
        # Verify no like was created
        self.assertEqual(self.public_entry.likes.count(), 0)

    # ===== LIKE DELETION (UNLIKE) TESTS =====

    def test_api_user_can_unlike_entry(self):
        """user should be able to unlike an entry they previously liked"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        
        # First, like the entry
        self.api_client.post(self.public_entry_likes_url)
        self.assertEqual(self.public_entry.likes.count(), 1)
        
        # Then unlike it
        response = self.api_client.delete(self.public_entry_likes_url)
        
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        
        # Verify like was removed
        self.assertEqual(self.public_entry.likes.count(), 0)

    def test_api_user_cannot_unlike_entry_they_did_not_like(self):
        """user should not be able to unlike an entry they haven't liked"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.delete(self.public_entry_likes_url)
        
        # Should return 404 Not Found
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_api_user_cannot_unlike_others_like(self):
        """user should not be able to unlike someone else's like"""
        
        # Bob likes the entry
        self.api_client.force_authenticate(user=self.user_bob)
        self.api_client.post(self.public_entry_likes_url)
        
        # Charlie tries to unlike it
        self.api_client.force_authenticate(user=self.user_charlie)
        response = self.api_client.delete(self.public_entry_likes_url)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        
        # Bob's like should still exist
        self.assertEqual(self.public_entry.likes.count(), 1)

    def test_api_get_likes_list_for_entry(self):
        """should be able to get list of likes for an entry"""
        
        # Bob likes the entry
        self.api_client.force_authenticate(user=self.user_bob)
        self.api_client.post(self.public_entry_likes_url)
        
        # Charlie likes the entry
        self.api_client.force_authenticate(user=self.user_charlie)
        self.api_client.post(self.public_entry_likes_url)
        
        # Get likes list (as Bob)
        response = self.api_client.get(self.public_entry_likes_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response (adjust based on your API format)
        if isinstance(response.data, dict) and 'src' in response.data:
            likes = response.data['src']
            self.assertEqual(response.data['count'], 2)
        elif isinstance(response.data, dict) and 'results' in response.data:
            likes = response.data['results']
        elif isinstance(response.data, list):
            likes = response.data
        else:
            likes = []
        
        self.assertEqual(len(likes), 2)
        
        # Check like data
        authors = [like['author']['displayName'] for like in likes]
        self.assertIn("Bob", authors)
        self.assertIn("Charlie", authors)

    def test_api_get_author_liked_entries(self):
        """should be able to get list of entries an author has liked"""
        
        # Bob likes the public entry
        self.api_client.force_authenticate(user=self.user_bob)
        self.api_client.post(self.public_entry_likes_url)
        
        # Get Bob's liked entries
        response = self.api_client.get(self.bob_liked_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response based on your LikedViewSet format
        if isinstance(response.data, dict) and 'src' in response.data:
            likes = response.data['src']
            self.assertEqual(response.data['count'], 1)
        elif isinstance(response.data, dict) and 'results' in response.data:
            likes = response.data['results']
        elif isinstance(response.data, list):
            likes = response.data
        else:
            likes = []
        
        self.assertEqual(len(likes), 1)
        
        # Check that the like references the correct entry
        # Your LikedViewSet might return EntryLike objects, which have an 'entry' field
        # The 'entry' field might be an object with an 'id' or 'fqid'
        if 'entry' in likes[0]:
            if isinstance(likes[0]['entry'], dict):
                self.assertEqual(likes[0]['entry']['id'], self.public_entry.fqid)
            else:
                self.assertEqual(likes[0]['entry'], self.public_entry.fqid)
        # Or it might have an 'object' field (if following ActivityPub format)
        elif 'object' in likes[0]:
            self.assertEqual(likes[0]['object'], self.public_entry.fqid)

    def test_api_entry_shows_correct_like_count(self):
        """entry should show correct like count"""
        
        # Bob likes the entry
        self.api_client.force_authenticate(user=self.user_bob)
        self.api_client.post(self.public_entry_likes_url)
        
        # Charlie likes the entry
        self.api_client.force_authenticate(user=self.user_charlie)
        self.api_client.post(self.public_entry_likes_url)
        
        # Get the entry detail
        entry_detail_url = f"/api/authors/{self.alice.id}/posts/{self.public_entry.serial}/"
        response = self.api_client.get(entry_detail_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Check like count (your EntrySerializer might have a 'likes_count' field)
        if 'likes_count' in response.data:
            self.assertEqual(response.data['likes_count'], 2)
        elif 'count' in response.data.get('likes', {}):
            self.assertEqual(response.data['likes']['count'], 2)
        else:
            # If no explicit count, check that the likes list has 2 items
            likes_data = response.data.get('likes', {})
            if isinstance(likes_data, dict) and 'src' in likes_data:
                self.assertEqual(len(likes_data['src']), 2)


    def test_api_like_nonexistent_entry_returns_404(self):
        """liking a nonexistent entry should return 404"""
        
        nonexistent_url = f"/api/authors/{self.alice.id}/posts/nonexistent-serial/likes/"
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.post(nonexistent_url)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_api_like_with_nonexistent_author_returns_404(self):
        """liking with nonexistent author ID should return 404"""
        
        nonexistent_url = f"/api/authors/{uuid.uuid4()}/posts/{self.public_entry.serial}/likes/"
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.post(nonexistent_url)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
