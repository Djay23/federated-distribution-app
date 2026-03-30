from unittest.mock import patch, Mock

from django.contrib.auth.models import User
from django.urls import reverse, NoReverseMatch
from rest_framework import status
from rest_framework.test import APITestCase

from social.github_activity import import_github_activity_for_author
from social.models import Author, Entry, EntryVisibility


class GitHubActivityToEntriesUserStoryTests(APITestCase):
    """
    Tests for US #5
    As an author, I want to my (new, public) GitHub activity to be automatically turned into public entries, so everyone can see my GitHub activity too.
    """

    def _url(self, name: str, fallback_path: str, **kwargs) -> str:
        try:
            return reverse(name, kwargs=kwargs)
        except NoReverseMatch:
            return fallback_path.format(**kwargs)

    def setUp(self):
        self.user = User.objects.create_user(
            username="alice",
            password="Testpassword123!!",
            is_active=True,
            first_name="Alice",
            last_name="Dev",
        )

        
        self.author, _ = Author.objects.get_or_create(
            user=self.user,
            defaults={"display_name": "Alice Dev", "is_local": True},
        )
        if not self.author.display_name:
            self.author.display_name = "Alice Dev"
        if hasattr(self.author, "is_local"):
            self.author.is_local = True

        self.author.github = "https://github.com/alice"
        self.author.save()

    @patch("social.github_activity.requests.get")
    def test_new_github_events_create_public_entries(self, mock_get):
        """
        New public GitHub events become PUBLIC entries.
        """
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [
            {
                "id": "evt_1",
                "type": "PushEvent",
                "repo": {"name": "alice/repo"},
                "created_at": "2026-03-01T12:00:00Z",
            },
            {
                "id": "evt_2",
                "type": "IssuesEvent",
                "repo": {"name": "alice/repo"},
                "created_at": "2026-03-01T13:00:00Z",
            },
        ]
        mock_get.return_value = mock_resp

        created_count = import_github_activity_for_author(self.author, limit=5, throttle_minutes=0)
        self.assertEqual(created_count, 2)

        self.assertEqual(Entry.objects.filter(author=self.author).count(), 2)
        self.assertTrue(
            Entry.objects.filter(author=self.author, visibility=EntryVisibility.PUBLIC).exists()
        )

    @patch("social.github_activity.requests.get")
    def test_github_ingest_is_idempotent_no_duplicate_entries(self, mock_get):
        """
        importing the same event twice should not create duplicates because github_event_id is unique.
        """
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [
            {
                "id": "evt_1",
                "type": "PushEvent",
                "repo": {"name": "alice/repo"},
                "created_at": "2026-03-01T12:00:00Z",
            }
        ]
        mock_get.return_value = mock_resp

        first = import_github_activity_for_author(self.author, limit=5, throttle_minutes=0)
        second = import_github_activity_for_author(self.author, limit=5, throttle_minutes=0)

        self.assertEqual(first, 1)
        self.assertEqual(second, 0)
        self.assertEqual(Entry.objects.filter(author=self.author).count(), 1)

    @patch("social.github_activity.requests.get")
    def test_throttle_prevents_reimport_within_window(self, mock_get):
        """
        Throttle behavior: a second import within throttle window should do nothing
        """
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [
            {
                "id": "evt_1",
                "type": "PushEvent",
                "repo": {"name": "alice/repo"},
                "created_at": "2026-03-01T12:00:00Z",
            }
        ]
        mock_get.return_value = mock_resp

        first = import_github_activity_for_author(self.author, limit=5, throttle_minutes=10)
        second = import_github_activity_for_author(self.author, limit=5, throttle_minutes=10)

        self.assertEqual(first, 1)
        self.assertEqual(second, 0)
        self.assertEqual(Entry.objects.filter(author=self.author).count(), 1)
    
    def test_public_github_entries_visible_via_posts_api(self):
        """
        API-level verification: an authenticated user can see a public GitHub entry
        from the author's posts endpoint.
        """
        Entry.objects.create(
            author=self.author,
            title="GitHub: PushEvent",
            content="alice pushed to alice/repo",
            visibility=EntryVisibility.PUBLIC,
            github_event_id="evt_visible",
        )

        posts_url = self._url(
            "author-posts",
            "/api/authors/{author_id}/posts/",
            author_id=str(self.author.id),
        )

        self.client.force_login(self.user)

        resp = self.client.get(posts_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        body = resp.content.decode("utf-8").lower()
        self.assertIn("github", body)
        self.assertIn("push", body)