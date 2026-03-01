from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author, Entry, EntryContentType, EntryVisibility, FollowRequest


class EntryDetailPageTests(TestCase):
    """Tests for the public entry detail page (entry_detail_page view)."""

    def setUp(self):
        self.alice_user = User.objects.create_user(username="alice", password="pass123")
        self.alice_author = Author.objects.get(user=self.alice_user)
        self.alice_author.display_name = "Alice A."
        self.alice_author.is_local = True
        self.alice_author.save()

        self.bob_user = User.objects.create_user(username="bob", password="pass123")
        self.bob_author = Author.objects.get(user=self.bob_user)
        self.bob_author.display_name = "Bob B."
        self.bob_author.is_local = True
        self.bob_author.save()

        self.public_entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.alice_author.id}/posts/public-1",
            serial="public-1",
            author=self.alice_author,
            title="Public Post",
            content="Public content here",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        self.unlisted_entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.alice_author.id}/posts/unlisted-1",
            serial="unlisted-1",
            author=self.alice_author,
            title="Unlisted Post",
            content="Unlisted content here",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.UNLISTED,
        )

        self.friends_entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.alice_author.id}/posts/friends-1",
            serial="friends-1",
            author=self.alice_author,
            title="Friends Only Post",
            content="Friends only content here",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
        )

        self.deleted_entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.alice_author.id}/posts/deleted-1",
            serial="deleted-1",
            author=self.alice_author,
            title="Deleted Post",
            content="Deleted content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.DELETED,
        )

    def _detail_url(self, author, serial):
        return reverse("entry-detail-page", kwargs={
            "author_id": author.id,
            "serial": serial,
        })

    # --- PUBLIC posts ---

    def test_public_post_accessible_without_login(self):
        """Anyone can view a PUBLIC post without authentication."""
        url = self._detail_url(self.alice_author, "public-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public Post")
        self.assertContains(response, "Public content here")

    def test_public_post_accessible_by_logged_in_user(self):
        """A logged-in user can view a PUBLIC post."""
        self.client.force_login(self.bob_user)
        url = self._detail_url(self.alice_author, "public-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public Post")

    # --- UNLISTED posts ---

    def test_unlisted_post_accessible_without_login(self):
        """Unlisted posts are viewable by anyone with the link."""
        url = self._detail_url(self.alice_author, "unlisted-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unlisted Post")

    def test_unlisted_post_accessible_by_logged_in_user(self):
        """A logged-in user can view an UNLISTED post."""
        self.client.force_login(self.bob_user)
        url = self._detail_url(self.alice_author, "unlisted-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unlisted Post")

    # --- DELETED posts ---

    def test_deleted_post_returns_404(self):
        """Deleted posts should return HTTP 404."""
        url = self._detail_url(self.alice_author, "deleted-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_deleted_post_returns_404_even_for_author(self):
        """Even the author should get 404 for a deleted post."""
        self.client.force_login(self.alice_user)
        url = self._detail_url(self.alice_author, "deleted-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    # --- FRIENDS_ONLY posts ---

    def test_friends_only_post_forbidden_for_anonymous(self):
        """Anonymous users should be denied access to friends-only posts."""
        url = self._detail_url(self.alice_author, "friends-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

    def test_friends_only_post_forbidden_for_non_friend(self):
        """A logged-in user who is NOT a mutual friend should be denied."""
        self.client.force_login(self.bob_user)
        url = self._detail_url(self.alice_author, "friends-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

    def test_friends_only_post_forbidden_with_one_way_follow(self):
        """One-way follow (not mutual) should still be denied."""
        FollowRequest.objects.create(
            fqid=f"http://localhost/api/authors/{self.bob_author.id}/follow_requests/to-alice",
            actor=self.bob_author,
            object=self.alice_author,
            status=FollowRequest.Status.ACCEPTED,
        )
        self.client.force_login(self.bob_user)
        url = self._detail_url(self.alice_author, "friends-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

    def test_friends_only_post_accessible_by_mutual_friend(self):
        """Mutual friends should be able to view friends-only posts."""
        FollowRequest.objects.create(
            fqid=f"http://localhost/api/authors/{self.bob_author.id}/follow_requests/to-alice",
            actor=self.bob_author,
            object=self.alice_author,
            status=FollowRequest.Status.ACCEPTED,
        )
        FollowRequest.objects.create(
            fqid=f"http://localhost/api/authors/{self.alice_author.id}/follow_requests/to-bob",
            actor=self.alice_author,
            object=self.bob_author,
            status=FollowRequest.Status.ACCEPTED,
        )
        self.client.force_login(self.bob_user)
        url = self._detail_url(self.alice_author, "friends-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Friends Only Post")

    def test_friends_only_post_accessible_by_owner(self):
        """The post author should always be able to view their own friends-only post."""
        self.client.force_login(self.alice_user)
        url = self._detail_url(self.alice_author, "friends-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Friends Only Post")

    def test_friends_only_post_forbidden_with_pending_follow(self):
        """Pending (not yet accepted) mutual follows should still be denied."""
        FollowRequest.objects.create(
            fqid=f"http://localhost/api/authors/{self.bob_author.id}/follow_requests/to-alice-pending",
            actor=self.bob_author,
            object=self.alice_author,
            status=FollowRequest.Status.PENDING,
        )
        FollowRequest.objects.create(
            fqid=f"http://localhost/api/authors/{self.alice_author.id}/follow_requests/to-bob-pending",
            actor=self.alice_author,
            object=self.bob_author,
            status=FollowRequest.Status.PENDING,
        )
        self.client.force_login(self.bob_user)
        url = self._detail_url(self.alice_author, "friends-1")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

    # --- 404 for missing resources ---

    def test_nonexistent_author_returns_404(self):
        """A non-existent author ID should return 404."""
        url = reverse("entry-detail-page", kwargs={
            "author_id": "00000000-0000-0000-0000-000000000000",
            "serial": "anything",
        })
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_nonexistent_serial_returns_404(self):
        """A non-existent serial for an existing author should return 404."""
        url = self._detail_url(self.alice_author, "no-such-serial")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    # --- Template context ---

    def test_context_contains_entry_and_author(self):
        """The template context should include both 'entry' and 'author'."""
        url = self._detail_url(self.alice_author, "public-1")
        response = self.client.get(url)
        self.assertIn("entry", response.context)
        self.assertIn("author", response.context)
        self.assertEqual(response.context["entry"].serial, "public-1")
        self.assertEqual(response.context["author"].id, self.alice_author.id)

    def test_entry_has_like_count_annotation(self):
        """The entry in context should have a like_count annotation."""
        url = self._detail_url(self.alice_author, "public-1")
        response = self.client.get(url)
        entry = response.context["entry"]
        self.assertTrue(hasattr(entry, "like_count"))
        self.assertEqual(entry.like_count, 0)
