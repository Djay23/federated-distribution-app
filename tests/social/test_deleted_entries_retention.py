from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author, Entry, EntryContentType, EntryVisibility


class DeletedEntriesRetentionTests(TestCase):
    """US/62: deleted entries stay in DB but disappear from UI and API surfaces."""

    def setUp(self):
        """Create owner/viewer authors and one entry that will be soft-deleted for assertions."""
        self.owner_user = User.objects.create_user(username="owner", password="pass123")
        self.owner_author = Author.objects.get(user=self.owner_user)
        self.owner_author.display_name = "Owner"
        self.owner_author.is_local = True
        self.owner_author.save()

        self.viewer_user = User.objects.create_user(username="viewer", password="pass123")
        self.viewer_author = Author.objects.get(user=self.viewer_user)
        self.viewer_author.display_name = "Viewer"
        self.viewer_author.is_local = True
        self.viewer_author.save()

        self.active_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/active-1",
            serial="active-1",
            author=self.owner_author,
            title="Active post",
            content="Still visible",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        self.deleted_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/deleted-1",
            serial="deleted-1",
            author=self.owner_author,
            title="Deleted post",
            content="Should be hidden",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )
        self.deleted_entry.soft_delete()

    def _author_posts_api(self):
        """Return API list URL for the owner's entries."""
        return f"/api/authors/{self.owner_author.id}/posts/"

    def _entry_api(self, serial):
        """Return API detail URL for a specific owner entry serial."""
        return f"/api/authors/{self.owner_author.id}/posts/{serial}/"

    def test_soft_deleted_entry_is_retained_in_database(self):
        """Verify soft delete keeps entry row in DB for node-admin audit purposes."""
        self.assertTrue(Entry.objects.filter(pk=self.deleted_entry.pk).exists())
        retained = Entry.objects.get(pk=self.deleted_entry.pk)
        self.assertEqual(retained.visibility, EntryVisibility.DELETED)
        self.assertIsNotNone(retained.deleted_at)

    def test_deleted_entry_hidden_from_owner_profile_ui(self):
        """Verify deleted entries are not rendered on owner's profile page."""
        self.client.force_login(self.owner_user)
        response = self.client.get(
            reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Active post")
        self.assertNotContains(response, "Deleted post")

    def test_deleted_entry_hidden_from_other_authors_profile_ui(self):
        """Verify deleted entries are not rendered for other local authors viewing profile."""
        self.client.force_login(self.viewer_user)
        response = self.client.get(
            reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Active post")
        self.assertNotContains(response, "Deleted post")

    def test_deleted_entry_hidden_from_stream_ui(self):
        """Verify deleted entries do not appear in authenticated stream view."""
        self.client.force_login(self.viewer_user)
        response = self.client.get(reverse("stream-page"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Active post")
        self.assertNotContains(response, "Deleted post")

    def test_deleted_entry_hidden_from_public_entries_ui(self):
        """Verify deleted entries do not appear in public entries browse page."""
        self.client.force_login(self.viewer_user)
        response = self.client.get(reverse("public-entries-page"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Active post")
        self.assertNotContains(response, "Deleted post")

    def test_deleted_entry_detail_returns_404_in_api(self):
        """Verify API detail endpoint hides deleted entries by returning 404."""
        self.client.force_login(self.owner_user)
        response = self.client.get(self._entry_api(self.deleted_entry.serial))

        self.assertEqual(response.status_code, 404)

    def test_deleted_entry_hidden_from_owner_api_list(self):
        """Verify API list endpoint excludes deleted entries even for owner."""
        self.client.force_login(self.owner_user)
        response = self.client.get(self._author_posts_api())

        self.assertEqual(response.status_code, 200)
        titles = [item["title"] for item in response.data]
        self.assertIn("Active post", titles)
        self.assertNotIn("Deleted post", titles)

    def test_deleted_entry_hidden_from_non_owner_api_list(self):
        """Verify API list endpoint excludes deleted entries for other authenticated authors."""
        self.client.force_login(self.viewer_user)
        response = self.client.get(self._author_posts_api())

        self.assertEqual(response.status_code, 200)
        titles = [item["title"] for item in response.data]
        self.assertIn("Active post", titles)
        self.assertNotIn("Deleted post", titles)
    '''
    def test_deleted_entry_hidden_from_unauthenticated_api_list(self):
        """Verify API list endpoint excludes deleted entries for unauthenticated clients."""
        response = self.client.get(self._author_posts_api())

        self.assertEqual(response.status_code, 200)
        titles = [item["title"] for item in response.data]
        self.assertIn("Active post", titles)
        self.assertNotIn("Deleted post", titles)
    '''
    def test_owner_can_query_deleted_entries_directly_from_db(self):
        """Verify deleted entries remain queryable directly from DB by deleted visibility."""
        deleted_entries = Entry.objects.filter(author=self.owner_author, visibility=EntryVisibility.DELETED)

        self.assertEqual(deleted_entries.count(), 1)
        self.assertEqual(deleted_entries.first().serial, self.deleted_entry.serial)
