import uuid
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
import datetime

from social.models import Author, Entry, FollowRequest, EntryVisibility


class FriendsOnlyEntriesAPITests(TestCase):
    """
    API Tests for US 25: As an author, I want to be able to make my entries "friends-only,"
    so that I don't have to worry about people I don't know seeing them.
    """

    def setUp(self):
        """set up test data"""
        # Create API client
        self.api_client = APIClient()
        
        # create users
        self.user_alice = User.objects.create_user(username="alice", password="pass123")
        self.user_bob = User.objects.create_user(username="bob", password="pass123")
        self.user_charlie = User.objects.create_user(username="charlie", password="pass123")
        
        # get authors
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
        # Charlie ahs no relationships

        # Bob follows Alice
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/follow-requests/{uuid.uuid4().hex}",  # ADD THIS
            actor=self.bob,
            object=self.alice,
            msg_summary="Bob wants to follow Alice",
            status=FollowRequest.Status.ACCEPTED
        )
        
        # Alice follows Bob (making them mutual friends)
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/follow-requests/{uuid.uuid4().hex}",  # ADD THIS
            actor=self.alice,
            object=self.bob,
            msg_summary="Alice wants to follow Bob",
            status=FollowRequest.Status.ACCEPTED
        )
            
        # Create a friends-only entry by Alice
        self.friends_entry = Entry.objects.create(
            author=self.alice,
            title="Friends Only Post",
            content="Only friends can see this",
            visibility=EntryVisibility.FRIENDS_ONLY,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # Create a public entry by Alice (for comparison)
        self.public_entry = Entry.objects.create(
            author=self.alice,
            title="Public Post",
            content="Everyone can see this",
            visibility=EntryVisibility.PUBLIC,
            serial=uuid.uuid4().hex,
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/{uuid.uuid4().hex}"
        )
        
        # API endpoints
        self.author_posts_url = f"/api/authors/{self.alice.id}/posts/"
        self.entry_detail_url = f"/api/authors/{self.alice.id}/posts/{self.friends_entry.serial}/"

    # for api coverage

    def test_api_friend_can_see_friends_only_entry_in_post_list(self):
        """Friend should see friends-only entry in author's post list"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(self.author_posts_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        entry_titles = [e['title'] for e in entries]
        
        # Bob should see both public and friends-only posts
        self.assertIn("Public Post", entry_titles)
        self.assertIn("Friends Only Post", entry_titles)
        self.assertEqual(len(entry_titles), 2)

    def test_api_friend_can_view_friends_only_entry_detail(self):
        """Friend should be able to view friends-only entry detail"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        response = self.api_client.get(self.entry_detail_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], "Friends Only Post")
        self.assertEqual(response.data['visibility'], "FRIENDS_ONLY")

    def test_api_non_friend_cannot_see_friends_only_entry_in_post_list(self):
        """Non-friend should not see friends-only entry in author's post list"""
        
        self.api_client.force_authenticate(user=self.user_charlie)
        response = self.api_client.get(self.author_posts_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        entry_titles = [e['title'] for e in entries]
        
        # Charlie should only see public post
        self.assertIn("Public Post", entry_titles)
        self.assertNotIn("Friends Only Post", entry_titles)
        self.assertEqual(len(entry_titles), 1)

    def test_api_non_friend_cannot_view_friends_only_entry_detail(self):
        """Non-friend should NOT be able to view friends-only entry detail"""
        
        self.api_client.force_authenticate(user=self.user_charlie)
        response = self.api_client.get(self.entry_detail_url)
        
        # Should return 403 Forbidden or 404 Not Found
        self.assertIn(response.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])

    def test_api_owner_can_see_own_friends_only_entry_in_list(self):
        """Owner should see their own friends-only entry in their post list"""
        
        self.api_client.force_authenticate(user=self.user_alice)
        response = self.api_client.get(self.author_posts_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Parse response
        if isinstance(response.data, list):
            entries = response.data
        else:
            entries = response.data.get('results', response.data.get('src', []))
        
        entry_titles = [e['title'] for e in entries]
        
        # Alice should see all her posts
        self.assertIn("Public Post", entry_titles)
        self.assertIn("Friends Only Post", entry_titles)
        self.assertEqual(len(entry_titles), 2)

    def test_api_owner_can_view_own_friends_only_entry_detail(self):
        """Owner should be able to view their own friends-only entry detail"""
        
        self.api_client.force_authenticate(user=self.user_alice)
        response = self.api_client.get(self.entry_detail_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], "Friends Only Post")

    def test_api_unauthenticated_user_cannot_view_friends_only_entry(self):
        """Unauthenticated users should NOT be able to view friends-only entry"""
        
        # No authentication
        response = self.api_client.get(self.entry_detail_url)
        
        # Should return 401 Unauthorized, 403 Forbidden, or 404 Not Found
        self.assertIn(response.status_code, [
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
            status.HTTP_404_NOT_FOUND
        ])

    def test_api_owner_can_create_friends_only_entry(self):
        """Owner should be able to create a friends-only entry"""
        
        self.api_client.force_authenticate(user=self.user_alice)
        
        # Create a new friends-only entry via API
        new_entry_data = {
            "title": "New Friends Only Post",
            "content": "Created via API",
            "contentType": "text/plain",
            "visibility": EntryVisibility.FRIENDS_ONLY
        }
        
        response = self.api_client.post(self.author_posts_url, new_entry_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], "New Friends Only Post")
        self.assertEqual(response.data['visibility'], "FRIENDS_ONLY")
        
        # Verify it was created in database
        self.assertTrue(Entry.objects.filter(
            author=self.alice,
            title="New Friends Only Post",
            visibility=EntryVisibility.FRIENDS_ONLY
        ).exists())

    def test_api_non_owner_cannot_create_friends_only_entry_for_other(self):
        """Non-owner should NOT be able to create friends-only entry for another author"""
        
        self.api_client.force_authenticate(user=self.user_bob)
        
        new_entry_data = {
            "title": "Hacked Post",
            "content": "Should not be created",
            "contentType": "text/plain",
            "visibility": EntryVisibility.FRIENDS_ONLY
        }
        
        response = self.api_client.post(self.author_posts_url, new_entry_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # Verify it was not created
        self.assertFalse(Entry.objects.filter(title="Hacked Post").exists())