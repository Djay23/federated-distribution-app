import uuid
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
import datetime

from social.models import Author, Entry, Comment, CommentLike, EntryVisibility, FollowRequest, EntryContentType


class CommentLikesTests(TestCase):
    """
    Tests for User Story: As an author, I want to like comments that I can access,
    so I can show my appreciation.
    """

    def setUp(self):
        """Set up test data"""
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
        
        # Create a friends-only entry by Alice
        self.friends_entry = Entry.objects.create(
            author=self.alice,
            title="Friends Only Post",
            content="Only friends can see this",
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
        
        # Create comments on public entry
        self.comment1 = Comment.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.bob.id}/commented/{uuid.uuid4().hex}",
            author=self.bob,
            entry=self.public_entry,
            content="Great post!",
            content_type=EntryContentType.PLAIN
        )
        
        self.comment2 = Comment.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.charlie.id}/commented/{uuid.uuid4().hex}",
            author=self.charlie,
            entry=self.public_entry,
            content="Nice one!",
            content_type=EntryContentType.PLAIN
        )
        
        # Create a comment on friends-only entry
        self.friends_comment = Comment.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.bob.id}/commented/{uuid.uuid4().hex}",
            author=self.bob,
            entry=self.friends_entry,
            content="Friends only comment",
            content_type=EntryContentType.PLAIN
        )
        
        # URLs for testing (using reverse)
        self.like_comment_url = reverse('like-comment', kwargs={
            'author_id': self.alice.id,
            'serial': self.public_entry.serial,
            'comment_pk': self.comment1.id
        })
        
        self.unlike_comment_url = reverse('unlike-comment', kwargs={
            'author_id': self.alice.id,
            'serial': self.public_entry.serial,
            'comment_pk': self.comment1.id
        })
        
        self.friends_like_url = reverse('like-comment', kwargs={
            'author_id': self.alice.id,
            'serial': self.friends_entry.serial,
            'comment_pk': self.friends_comment.id
        })
        
        self.entry_detail_url = reverse('entry-detail-page', kwargs={
            'author_id': self.alice.id,
            'serial': self.public_entry.serial
        })

    # ===== LIKE COMMENT TESTS =====

    def test_user_can_like_comment(self):
        """user should be able to like a comment"""
        
        self.client.force_login(self.user_charlie)
        response = self.client.post(self.like_comment_url)
        
        # Should redirect back
        self.assertEqual(response.status_code, 302)
        
        # Verify like was created
        self.assertTrue(CommentLike.objects.filter(
            comment=self.comment1,
            author=self.charlie
        ).exists())
        
        # Verify like count increased
        self.assertEqual(self.comment1.likes.count(), 1)

    def test_user_cannot_like_same_comment_twice(self):
        """user should not be able to like the same comment twice"""
        
        self.client.force_login(self.user_charlie)
        
        # First like
        self.client.post(self.like_comment_url)
        self.assertEqual(self.comment1.likes.count(), 1)
        
        # Second like attempt
        self.client.post(self.like_comment_url)
        
        # Like count should still be 1
        self.assertEqual(self.comment1.likes.count(), 1)

    def test_unauthenticated_user_cannot_like_comment(self):
        """unauthenticated users should not be able to like comments"""
        
        # No login
        response = self.client.post(self.like_comment_url)
        
        # Should redirect to login
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)
        
        # Verify no like was created
        self.assertEqual(self.comment1.likes.count(), 0)

    def test_user_can_like_comment_on_public_entry(self):
        """user should be able to like comments on public entries"""
        
        self.client.force_login(self.user_charlie)
        response = self.client.post(self.like_comment_url)
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.comment1.likes.count(), 1)

    def test_friend_can_like_comment_on_friends_only_entry(self):
        """friend should be able to like comments on friends-only entries"""
        
        self.client.force_login(self.user_bob)  # Bob is friends with Alice
        response = self.client.post(self.friends_like_url)
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.friends_comment.likes.count(), 1)

    def test_non_friend_cannot_like_comment_on_friends_only_entry(self):
        """non-friend should NOT be able to like comments on friends-only entries"""
        
        # Charlie is not friends with Alice
        self.client.force_login(self.user_charlie)
        
        # Try to access the friends-only entry's page
        entry_url = reverse('entry-detail-page', kwargs={
            'author_id': self.alice.id,
            'serial': self.friends_entry.serial
        })
        response = self.client.get(entry_url)
        
        # Should be forbidden
        self.assertEqual(response.status_code, 403)

    # ===== UNLIKE COMMENT TESTS =====

    def test_user_can_unlike_comment(self):
        """user should be able to unlike a comment they previously liked"""
        
        self.client.force_login(self.user_charlie)
        
        # First like the comment
        self.client.post(self.like_comment_url)
        self.assertEqual(self.comment1.likes.count(), 1)
        
        # Then unlike it
        response = self.client.post(self.unlike_comment_url)
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.comment1.likes.count(), 0)

    def test_user_cannot_unlike_comment_they_did_not_like(self):
        """user should not be able to unlike a comment they haven't liked"""
        
        self.client.force_login(self.user_charlie)
        response = self.client.post(self.unlike_comment_url)
        
        # Should still redirect
        self.assertEqual(response.status_code, 302)
        
        # Like count should remain 0
        self.assertEqual(self.comment1.likes.count(), 0)

    def test_user_cannot_unlike_others_like(self):
        """user should not be able to unlike someone else's like"""
        
        # Charlie likes the comment
        self.client.force_login(self.user_charlie)
        self.client.post(self.like_comment_url)
        self.assertEqual(self.comment1.likes.count(), 1)
        
        # Bob tries to unlike it
        self.client.force_login(self.user_bob)
        response = self.client.post(self.unlike_comment_url)
        
        self.assertEqual(response.status_code, 302)
        
        # Charlie's like should still exist
        self.assertEqual(self.comment1.likes.count(), 1)

    # ===== LIKE COUNT TESTS =====

    def test_comment_shows_correct_like_count(self):
        """comment should show correct like count in the page"""
        
        # Charlie likes the comment
        self.client.force_login(self.user_charlie)
        self.client.post(self.like_comment_url)
        
        # View the entry detail page
        response = self.client.get(self.entry_detail_url)
        
        self.assertEqual(response.status_code, 200)
        
        # Check that the like count appears in the response
        self.assertContains(response, "1")
        
        # Bob likes the comment
        self.client.force_login(self.user_bob)
        self.client.post(self.like_comment_url)
        
        # View the entry detail page again
        response = self.client.get(self.entry_detail_url)
        self.assertContains(response, "2")

    def test_like_count_updates_after_like_and_unlike(self):
        """like count should update correctly after like/unlike"""
        
        self.client.force_login(self.user_charlie)
        
        # Initial count should be 0
        self.assertEqual(self.comment1.likes.count(), 0)
        
        # After like, count should be 1
        self.client.post(self.like_comment_url)
        self.assertEqual(self.comment1.likes.count(), 1)
        
        # After unlike, count should be 0
        self.client.post(self.unlike_comment_url)
        self.assertEqual(self.comment1.likes.count(), 0)

    # ===== EDGE CASES =====

    def test_like_nonexistent_comment_returns_404(self):
        """liking a nonexistent comment should return 404"""
        
        nonexistent_url = reverse('like-comment', kwargs={
            'author_id': self.alice.id,
            'serial': self.public_entry.serial,
            'comment_pk': 99999  # Nonexistent comment ID
        })
        
        self.client.force_login(self.user_bob)
        response = self.client.post(nonexistent_url)
        
        self.assertEqual(response.status_code, 404)

    def test_like_comment_on_nonexistent_entry_returns_404(self):
        """liking a comment on a nonexistent entry should return 404"""
        
        nonexistent_url = reverse('like-comment', kwargs={
            'author_id': self.alice.id,
            'serial': 'nonexistent-serial',
            'comment_pk': self.comment1.id
        })
        
        self.client.force_login(self.user_bob)
        response = self.client.post(nonexistent_url)
        
        self.assertEqual(response.status_code, 404)

    def test_like_comment_on_deleted_entry_returns_404(self):
        """liking a comment on a deleted entry should return 404"""
        
        # Soft delete the entry
        self.public_entry.soft_delete()
        
        self.client.force_login(self.user_bob)
        response = self.client.post(self.like_comment_url)
        
        self.assertEqual(response.status_code, 404)

    def test_like_deleted_comment_returns_404(self):
        """liking a deleted comment should return 404"""
        
        # Soft delete the comment
        self.comment1.soft_delete()
        
        self.client.force_login(self.user_bob)
        response = self.client.post(self.like_comment_url)
        
        self.assertEqual(response.status_code, 404)