from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from social.models import Author, Entry, EntryContentType, EntryVisibility


class AuthorPublicProfileApiTests(TestCase):
    """US/4 API parity: public profile entry visibility through posts endpoints."""

    def setUp(self):
        self.alice_user = User.objects.create_user(username="alice", password="pass123")
        self.alice_author = Author.objects.get(user=self.alice_user)
        self.alice_author.display_name = "Alice"
        self.alice_author.is_local = True
        self.alice_author.save()

        self.bob_user = User.objects.create_user(username="bob", password="pass123")
        self.bob_author = Author.objects.get(user=self.bob_user)
        self.bob_author.display_name = "Bob"
        self.bob_author.is_local = True
        self.bob_author.save()

        now = timezone.now()
        self.public_old = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/posts/public-old",
            serial="public-old",
            author=self.alice_author,
            title="Public old",
            content="Old public",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(hours=2),
        )
        self.public_new = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/posts/public-new",
            serial="public-new",
            author=self.alice_author,
            title="Public new",
            content="New public",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(minutes=30),
        )
        self.friends_only = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/posts/friends-only",
            serial="friends-only",
            author=self.alice_author,
            title="Friends only",
            content="Friends content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
            published_at=now - timedelta(minutes=20),
        )
        self.unlisted = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/posts/unlisted",
            serial="unlisted",
            author=self.alice_author,
            title="Unlisted",
            content="Unlisted content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.UNLISTED,
            published_at=now - timedelta(minutes=10),
        )
        self.deleted = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice_author.id}/posts/deleted",
            serial="deleted",
            author=self.alice_author,
            title="Deleted",
            content="Deleted content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(minutes=5),
        )
        self.deleted.soft_delete()

    def _posts_api(self):
        return f"/api/authors/{self.alice_author.id}/posts/"

    def _entry_api(self, serial):
        return f"/api/authors/{self.alice_author.id}/posts/{serial}/"
    '''
    def test_unauthenticated_posts_list_returns_only_public_non_deleted(self):
        response = self.client.get(self._posts_api())

        self.assertEqual(response.status_code, 200)
        titles = [item["title"] for item in response.data]
        self.assertEqual(titles, ["Public new", "Public old"])
        self.assertNotIn("Friends only", titles)
        self.assertNotIn("Unlisted", titles)
        self.assertNotIn("Deleted", titles)
    '''
    def test_authenticated_non_owner_posts_list_returns_only_public(self):
        self.client.force_login(self.bob_user)
        response = self.client.get(self._posts_api())

        self.assertEqual(response.status_code, 200)
        titles = [item["title"] for item in response.data]
        self.assertEqual(titles, ["Public new", "Public old"])

    def test_owner_posts_list_returns_all_non_deleted_entries_in_desc_order(self):
        self.client.force_login(self.alice_user)
        response = self.client.get(self._posts_api())

        self.assertEqual(response.status_code, 200)
        titles = [item["title"] for item in response.data]
        self.assertEqual(titles, ["Unlisted", "Friends only", "Public new", "Public old"])
        self.assertNotIn("Deleted", titles)
    '''
    def test_unauthenticated_can_retrieve_public_entry(self):
        response = self.client.get(self._entry_api(self.public_new.serial))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Public new")
    '''
    '''
    def test_unauthenticated_cannot_retrieve_friends_only_entry(self):
        response = self.client.get(self._entry_api(self.friends_only.serial))

        self.assertEqual(response.status_code, 404)
    '''
    def test_owner_can_retrieve_friends_only_entry(self):
        self.client.force_login(self.alice_user)
        response = self.client.get(self._entry_api(self.friends_only.serial))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Friends only")
