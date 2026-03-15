from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from social.models import Author, Entry, EntryContentType, EntryVisibility


class OwnerEntryVisibilityUntilDeletedTests(TestCase):
    """US 32: authors can always see entries they created until deleted."""

    def setUp(self):
        self.owner_user = User.objects.create_user(username="owner_visibility", password="pass123")
        self.owner_author = Author.objects.get(user=self.owner_user)
        self.owner_author.display_name = "Owner Visibility"
        self.owner_author.is_local = True
        self.owner_author.save()

        self.viewer_user = User.objects.create_user(username="viewer_visibility", password="pass123")
        self.viewer_author = Author.objects.get(user=self.viewer_user)
        self.viewer_author.display_name = "Viewer Visibility"
        self.viewer_author.is_local = True
        self.viewer_author.save()

        now = timezone.now()
        self.public_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/owner-public",
            serial="owner-public",
            author=self.owner_author,
            title="Owner public",
            content="Public content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(minutes=30),
        )
        self.friends_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/owner-friends",
            serial="owner-friends",
            author=self.owner_author,
            title="Owner friends-only",
            content="Friends content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
            published_at=now - timedelta(minutes=20),
        )
        self.unlisted_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/owner-unlisted",
            serial="owner-unlisted",
            author=self.owner_author,
            title="Owner unlisted",
            content="Unlisted content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.UNLISTED,
            published_at=now - timedelta(minutes=10),
        )
        self.deleted_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/owner-deleted",
            serial="owner-deleted",
            author=self.owner_author,
            title="Owner deleted",
            content="Deleted content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(minutes=5),
        )
        self.deleted_entry.soft_delete()

    def _posts_api(self):
        return f"/api/authors/{self.owner_author.id}/posts/"

    def _entry_api(self, serial):
        return f"/api/authors/{self.owner_author.id}/posts/{serial}/"

    def _profile_page(self):
        return f"/authors/{self.owner_author.id}/"

    def test_owner_profile_page_shows_all_own_non_deleted_entries(self):
        self.client.force_login(self.owner_user)

        response = self.client.get(self._profile_page())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Owner public")
        self.assertContains(response, "Owner friends-only")
        self.assertContains(response, "Owner unlisted")
        self.assertNotContains(response, "Owner deleted")

    def test_owner_posts_api_list_contains_all_own_non_deleted_entries(self):
        self.client.force_login(self.owner_user)

        response = self.client.get(self._posts_api())

        self.assertEqual(response.status_code, 200)
        titles = [item["title"] for item in response.data]
        self.assertIn("Owner public", titles)
        self.assertIn("Owner friends-only", titles)
        self.assertIn("Owner unlisted", titles)
        self.assertNotIn("Owner deleted", titles)

    def test_owner_can_retrieve_own_entries_until_they_are_deleted(self):
        self.client.force_login(self.owner_user)

        public_response = self.client.get(self._entry_api(self.public_entry.serial))
        friends_response = self.client.get(self._entry_api(self.friends_entry.serial))
        unlisted_response = self.client.get(self._entry_api(self.unlisted_entry.serial))

        self.assertEqual(public_response.status_code, 200)
        self.assertEqual(friends_response.status_code, 200)
        self.assertEqual(unlisted_response.status_code, 200)

    def test_deleted_entry_is_hidden_from_owner_profile_and_api(self):
        self.client.force_login(self.owner_user)

        delete_response = self.client.delete(self._entry_api(self.unlisted_entry.serial))
        self.assertEqual(delete_response.status_code, 204)

        list_response = self.client.get(self._posts_api())
        self.assertEqual(list_response.status_code, 200)
        list_titles = [item["title"] for item in list_response.data]
        self.assertNotIn("Owner unlisted", list_titles)

        detail_response = self.client.get(self._entry_api(self.unlisted_entry.serial))
        self.assertEqual(detail_response.status_code, 404)

        profile_response = self.client.get(self._profile_page())
        self.assertEqual(profile_response.status_code, 200)
        self.assertNotContains(profile_response, "Owner unlisted")
