from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from social.models import Author, Entry, EntryContentType, EntryVisibility, FollowRequest


class AuthorPublicProfilePageTests(TestCase):
    """US/4"""

    def setUp(self):
        """Create baseline authors and entries used across profile page tests."""
        self.alice_user = User.objects.create_user(username="alice", password="pass123")
        self.alice_author = Author.objects.get(user=self.alice_user)
        self.alice_author.display_name = "Alice A."
        self.alice_author.description = "Hi, I write about distributed systems."
        self.alice_author.github = "https://github.com/alice"
        self.alice_author.host = "http://localhost:8000/api/"
        self.alice_author.is_local = True
        self.alice_author.save()

        self.bob_user = User.objects.create_user(username="bob", password="pass123")
        self.bob_author = Author.objects.get(user=self.bob_user)
        self.bob_author.display_name = "Bob B."
        self.bob_author.is_local = True
        self.bob_author.save()

        now = timezone.now()
        self.public_older = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/posts/public-older",
            serial="public-older",
            author=self.alice_author,
            title="Public older",
            content="Older public content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(hours=2),
        )
        self.public_newer = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/posts/public-newer",
            serial="public-newer",
            author=self.alice_author,
            title="Public newer",
            content="Newer public content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(minutes=10),
        )
        self.friends_only = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/posts/friends-only",
            serial="friends-only",
            author=self.alice_author,
            title="Friends only post",
            content="Friends only content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
            published_at=now - timedelta(minutes=5),
        )
        self.unlisted = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/posts/unlisted",
            serial="unlisted",
            author=self.alice_author,
            title="Unlisted post",
            content="Unlisted content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.UNLISTED,
            published_at=now - timedelta(minutes=3),
        )
        self.deleted = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/posts/deleted",
            serial="deleted",
            author=self.alice_author,
            title="Deleted post",
            content="Deleted content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.DELETED,
            published_at=now - timedelta(minutes=1),
        )

    def _profile_url(self, author):
        """Return the public profile URL for a given author."""
        return reverse("public-author-profile-page", kwargs={"author_id": author.id})

    def test_public_profile_page_is_accessible_without_login(self):
        """Verify anyone can open an author's profile page without authentication."""
        url = self._profile_url(self.alice_author)
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)

    def test_public_profile_page_shows_profile_information(self):
        """Verify public profile page shows the main profile fields for the author."""
        url = self._profile_url(self.alice_author)
        response = self.client.get(url)

        self.assertContains(response, "Alice A.")
        self.assertContains(response, "@alice")
        self.assertContains(response, "Hi, I write about distributed systems.")
        self.assertContains(response, "https://github.com/alice")
        self.assertContains(response, "Host: http://localhost:8000/api/")
        self.assertContains(response, "Public Posts")

    def test_public_profile_link_is_reachable_by_other_users(self):
        """Verify a different logged-in author can open another author's profile link."""
        self.client.force_login(self.bob_user)

        url = self._profile_url(self.alice_author)
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Alice A.")
        self.assertContains(response, "Public Posts")

    def test_owner_sees_owner_specific_controls(self):
        """Verify profile owner sees owner-only controls like edit/create/manage links."""
        self.client.force_login(self.alice_user)

        response = self.client.get(self._profile_url(self.alice_author))

        self.assertContains(response, "Your Posts")
        self.assertContains(response, reverse("public-author-profile-edit-page", kwargs={"author_id": self.alice_author.id}))
        self.assertContains(response, reverse("public-author-post-create-page", kwargs={"author_id": self.alice_author.id}))
        self.assertContains(response, reverse("follow-requests-page", kwargs={"author_id": self.alice_author.id}))

    def test_non_owner_does_not_see_owner_controls(self):
        """Verify non-owners do not see owner-only profile management controls."""
        self.client.force_login(self.bob_user)

        response = self.client.get(self._profile_url(self.alice_author))

        self.assertContains(response, "Public Posts")
        self.assertNotContains(response, "Your Posts")
        self.assertNotContains(response, reverse("public-author-profile-edit-page", kwargs={"author_id": self.alice_author.id}))
        self.assertNotContains(response, reverse("public-author-post-create-page", kwargs={"author_id": self.alice_author.id}))

    def test_non_friend_sees_only_public_entries(self):
        """Verify non-friends can only see public entries on the profile page."""
        self.client.force_login(self.bob_user)

        response = self.client.get(self._profile_url(self.alice_author))

        self.assertContains(response, "Public older")
        self.assertContains(response, "Public newer")
        self.assertNotContains(response, "Friends only post")
        self.assertNotContains(response, "Unlisted post")
        self.assertNotContains(response, "Deleted post")

    def test_friend_sees_public_and_friends_only_entries(self):
        """Verify mutual friends can see both public and friends-only entries."""
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.bob_author.id}/follow_requests/to-alice",
            actor=self.bob_author,
            object=self.alice_author,
            status=FollowRequest.Status.ACCEPTED,
        )
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/follow_requests/to-bob",
            actor=self.alice_author,
            object=self.bob_author,
            status=FollowRequest.Status.ACCEPTED,
        )

        self.client.force_login(self.bob_user)
        response = self.client.get(self._profile_url(self.alice_author))

        self.assertContains(response, "Public older")
        self.assertContains(response, "Public newer")
        self.assertContains(response, "Friends only post")
        self.assertContains(response, "🤝 Friend")
        self.assertNotContains(response, "Unlisted post")
        self.assertNotContains(response, "Deleted post")

    def test_entries_are_sorted_most_recent_first_for_visitors(self):
        """Verify visible entries are rendered in descending published date order."""
        self.client.force_login(self.bob_user)

        response = self.client.get(self._profile_url(self.alice_author))
        content = response.content.decode("utf-8")

        self.assertLess(content.find("Public newer"), content.find("Public older"))

    def test_page_shows_no_posts_message_when_no_visible_entries(self):
        """Verify empty-state message appears when viewer has no visible entries to see."""
        no_posts_user = User.objects.create_user(username="charlie", password="pass123")
        no_posts_author = Author.objects.get(user=no_posts_user)
        no_posts_author.display_name = "Charlie"
        no_posts_author.is_local = True
        no_posts_author.save()

        Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{no_posts_author.id}/posts/hidden",
            serial="hidden",
            author=no_posts_author,
            title="Hidden",
            content="Hidden",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
        )

        response = self.client.get(self._profile_url(no_posts_author))
        self.assertContains(response, "No posts yet.")

    def test_profile_hides_optional_fields_when_blank(self):
        """Verify optional profile fields are hidden or gracefully handled when blank."""
        optional_user = User.objects.create_user(username="dana", password="pass123")
        optional_author = Author.objects.get(user=optional_user)
        optional_author.display_name = "Dana"
        optional_author.description = ""
        optional_author.github = ""
        optional_author.host = ""
        optional_author.save()

        response = self.client.get(self._profile_url(optional_author))

        self.assertNotContains(response, "GitHub:")
        self.assertContains(response, "Host:")

    def test_remote_author_profile_uses_remote_user_fallback(self):
        """Verify remote authors render with fallback username text in profile header."""
        remote_author = Author.objects.create(
            user=None,
            display_name="Remote Person",
            description="Remote profile",
            github="",
            host="https://remote-node.example/api/",
            is_local=False,
        )

        response = self.client.get(self._profile_url(remote_author))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "@remote_user")
        self.assertContains(response, "Remote Person")
        self.assertContains(response, "Host: https://remote-node.example/api/")

    def test_pending_follow_request_shows_pending_button(self):
        """Verify pending follow state shows a disabled pending action in the UI."""
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.bob_author.id}/follow_requests/pending",
            actor=self.bob_author,
            object=self.alice_author,
            status=FollowRequest.Status.PENDING,
        )

        self.client.force_login(self.bob_user)
        response = self.client.get(self._profile_url(self.alice_author))

        self.assertContains(response, "Pending")
    '''
    @patch("social.views.sync_pending_outbound_follows")
    def test_fresh_remote_pending_follow_does_not_auto_sync(self, mock_sync):
        """A fresh remote follow should stay pending on the immediate profile redirect."""
        remote_author = Author.objects.create(
            display_name="Remote Person",
            host="https://remote-node.example/api/",
            fqid="https://remote-node.example/api/authors/remote-1",
            is_local=False,
        )
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.bob_author.id}/follow_requests/remote-pending",
            actor=self.bob_author,
            object=remote_author,
            status=FollowRequest.Status.PENDING,
            created_at=timezone.now(),
        )

        self.client.force_login(self.bob_user)
        response = self.client.get(self._profile_url(remote_author))

        self.assertContains(response, "Pending")
        mock_sync.assert_not_called()
    '''
    def test_accepted_follow_request_shows_unfollow_button(self):
        """Verify accepted follow state shows the unfollow action in the UI."""
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.bob_author.id}/follow_requests/accepted",
            actor=self.bob_author,
            object=self.alice_author,
            status=FollowRequest.Status.ACCEPTED,
        )

        self.client.force_login(self.bob_user)
        response = self.client.get(self._profile_url(self.alice_author))

        self.assertContains(response, "Unfollow")

    def test_rejected_follow_request_shows_follow_button(self):
        """Rejected follow state should behave like no active request on the profile page."""
        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.bob_author.id}/follow_requests/rejected",
            actor=self.bob_author,
            object=self.alice_author,
            status=FollowRequest.Status.REJECTED,
        )

        self.client.force_login(self.bob_user)
        response = self.client.get(self._profile_url(self.alice_author))

        self.assertContains(response, "Follow")
        self.assertNotContains(response, "Pending")

    def test_default_follow_action_shows_follow_button(self):
        """Verify default state (no request yet) shows the follow action."""
        self.client.force_login(self.bob_user)
        response = self.client.get(self._profile_url(self.alice_author))

        self.assertContains(response, "Follow")

    def test_unknown_author_profile_returns_404(self):
        """Verify requesting a non-existent author profile returns HTTP 404."""
        unknown_author_id = "00000000-0000-0000-0000-000000000000"
        url = reverse("public-author-profile-page", kwargs={"author_id": unknown_author_id})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)
