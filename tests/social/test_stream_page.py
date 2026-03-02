from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from social.models import Author, Entry, EntryContentType, EntryVisibility, FollowRequest


class StreamPageTests(TestCase):
    """
    US/22: As an author, I want my "stream" page to be sorted with the most recent entries first.
    US/26: As an author, I want my friends to see my friends-only, unlisted, and public entries in their stream.
    US/27: As an author, I want anyone following me to see my unlisted and public entries in their stream.
    US/28: As an author, I want everyone to see my public entries in their stream..
    """

    def setUp(self):
        self.alice_user = User.objects.create_user(username="alice", password="pass123")
        self.alice = Author.objects.get(user=self.alice_user)
        self.alice.display_name = "Alice"
        self.alice.is_local = True
        self.alice.host = "http://localhost:8000/api/"
        self.alice.save()

        self.bob_user = User.objects.create_user(username="bob", password="pass123")
        self.bob = Author.objects.get(user=self.bob_user)
        self.bob.display_name = "Bob"
        self.bob.is_local = True
        self.bob.host = "http://localhost:8000/api/"
        self.bob.save()

        self.charlie_user = User.objects.create_user(username="charlie", password="pass123")
        self.charlie = Author.objects.get(user=self.charlie_user)
        self.charlie.display_name = "Charlie"
        self.charlie.is_local = True
        self.charlie.host = "http://localhost:8000/api/"
        self.charlie.save()

        now = timezone.now()

        self.alice_public = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/alice-public",
            serial="alice-public",
            author=self.alice,
            title="Alice Public Post",
            content="Public content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(hours=3),
        )
        self.alice_unlisted = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/alice-unlisted",
            serial="alice-unlisted",
            author=self.alice,
            title="Alice Unlisted Post",
            content="Unlisted content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.UNLISTED,
            published_at=now - timedelta(hours=2),
        )
        self.alice_friends_only = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/alice-friends",
            serial="alice-friends",
            author=self.alice,
            title="Alice Friends Only Post",
            content="Friends only content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
            published_at=now - timedelta(hours=1),
        )
        self.alice_deleted = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/alice-deleted",
            serial="alice-deleted",
            author=self.alice,
            title="Alice Deleted Post",
            content="Deleted content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.DELETED,
            published_at=now - timedelta(minutes=30),
        )

        #Newer and older public posts for sorting tests
        self.alice_older = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/alice-older",
            serial="alice-older",
            author=self.alice,
            title="Alice Older Post",
            content="Older content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(days=2),
        )
        self.alice_newer = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/alice-newer",
            serial="alice-newer",
            author=self.alice,
            title="Alice Newer Post",
            content="Newer content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(minutes=5),
        )

    def _make_follow(self, actor, obj):
        return FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/authors/{obj.id}/followers/{actor.id}",
            actor=actor,
            object=obj,
            status=FollowRequest.Status.ACCEPTED,
        )

    def _stream_url(self):
        return reverse("stream-page")

    # --- US/22: Stream sorted most recent first ---

    def test_stream_is_sorted_most_recent_first(self):
        """US/22: Verify stream entries are displayed most recent first."""
        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())
        content = response.content.decode("utf-8")

        self.assertLess(content.find("Alice Newer Post"), content.find("Alice Older Post"))

    def test_stream_requires_login(self):
        """Verify unauthenticated users cannot access the stream page."""
        response = self.client.get(self._stream_url())
        self.assertNotEqual(response.status_code, 200)

    # --- US/28: Everyone sees public entries ---

    def test_everyone_can_see_public_entries_in_stream(self):
        """US/28: Verify public entries appear in any logged-in user's stream."""
        self.client.force_login(self.charlie_user)
        response = self.client.get(self._stream_url())

        self.assertContains(response, "Alice Public Post")

    def test_public_entries_visible_without_following(self):
        """US/28: Verify public entries are visible even if you don't follow the author."""
        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())

        self.assertContains(response, "Alice Public Post")

    def test_deleted_entries_never_appear_in_stream(self):
        """Verify deleted entries never appear in the stream."""
        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())

        self.assertNotContains(response, "Alice Deleted Post")

    # --- US/27: Followers see unlisted and public entries ---

    def test_follower_sees_unlisted_entries_in_stream(self):
        """US/27: Verify a follower can see unlisted entries in their stream."""
        self._make_follow(self.bob, self.alice)

        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())

        self.assertContains(response, "Alice Unlisted Post")

    def test_follower_sees_public_entries_in_stream(self):
        """US/27: Verify a follower can see public entries in their stream."""
        self._make_follow(self.bob, self.alice)

        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())

        self.assertContains(response, "Alice Public Post")

    def test_non_follower_cannot_see_unlisted_entries(self):
        """US/27: Verify a non-follower cannot see unlisted entries in the stream."""
        self.client.force_login(self.charlie_user)
        response = self.client.get(self._stream_url())

        self.assertNotContains(response, "Alice Unlisted Post")

    def test_pending_follower_cannot_see_unlisted_entries(self):
        """US/27: Verify a pending follow request does not grant access to unlisted entries."""
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/followers/{self.bob.id}",
            actor=self.bob,
            object=self.alice,
            status=FollowRequest.Status.PENDING,
        )

        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())

        self.assertNotContains(response, "Alice Unlisted Post")

    def test_follower_cannot_see_friends_only_entries_without_mutual_follow(self):
        """US/27: Verify a one-way follower cannot see friends-only entries."""
        self._make_follow(self.bob, self.alice)

        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())

        self.assertNotContains(response, "Alice Friends Only Post")

    # --- US/26: Friends see friends-only, unlisted, and public entries ---

    def test_friend_sees_friends_only_entries_in_stream(self):
        """US/26: Verify mutual followers can see friends-only entries in their stream."""
        self._make_follow(self.bob, self.alice)
        self._make_follow(self.alice, self.bob)

        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())

        self.assertContains(response, "Alice Friends Only Post")

    def test_friend_sees_unlisted_entries_in_stream(self):
        """US/26: Verify mutual followers can see unlisted entries in their stream."""
        self._make_follow(self.bob, self.alice)
        self._make_follow(self.alice, self.bob)

        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())

        self.assertContains(response, "Alice Unlisted Post")

    def test_friend_sees_public_entries_in_stream(self):
        """US/26: Verify mutual followers can see public entries in their stream."""
        self._make_follow(self.bob, self.alice)
        self._make_follow(self.alice, self.bob)

        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())

        self.assertContains(response, "Alice Public Post")

    def test_friend_does_not_see_deleted_entries(self):
        """US/26: Verify mutual followers cannot see deleted entries."""
        self._make_follow(self.bob, self.alice)
        self._make_follow(self.alice, self.bob)

        self.client.force_login(self.bob_user)
        response = self.client.get(self._stream_url())

        self.assertNotContains(response, "Alice Deleted Post")