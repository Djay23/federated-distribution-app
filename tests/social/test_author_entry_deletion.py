from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author, Entry, EntryContentType, EntryVisibility


class AuthorEntryDeletionTests(TestCase):
    """US: 17"""

    def setUp(self):
        """Create owner/non-owner/viewer authors and baseline entries for delete flow tests."""
        self.owner_user = User.objects.create_user(username="owner", password="pass123")
        self.owner_author = Author.objects.get(user=self.owner_user)
        self.owner_author.display_name = "Owner"
        self.owner_author.is_local = True
        self.owner_author.save()

        self.other_user = User.objects.create_user(username="other", password="pass123")
        self.other_author = Author.objects.get(user=self.other_user)
        self.other_author.display_name = "Other"
        self.other_author.is_local = True
        self.other_author.save()

        self.viewer_user = User.objects.create_user(username="viewer", password="pass123")
        self.viewer_author = Author.objects.get(user=self.viewer_user)
        self.viewer_author.display_name = "Viewer"
        self.viewer_author.is_local = True
        self.viewer_author.save()

        self.entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/entry-1",
            serial="entry-1",
            author=self.owner_author,
            title="Delete me",
            content="Outdated content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        self.other_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.other_author.id}/posts/entry-other",
            serial="entry-other",
            author=self.other_author,
            title="Other entry",
            content="Other content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

    def _delete_url(self, author_id=None, serial=None):
        """Return delete URL for a specific author and entry serial."""
        return reverse(
            "public-author-post-delete-page",
            kwargs={
                "author_id": author_id or self.owner_author.id,
                "serial": serial or self.entry.serial,
            },
        )

    def test_unauthenticated_user_redirected_from_delete_page_get(self):
        """Verify unauthenticated users are redirected to login for delete confirmation page."""
        response = self.client.get(self._delete_url())

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_unauthenticated_user_redirected_from_delete_page_post(self):
        """Verify unauthenticated delete submit redirects and does not change entry state."""
        response = self.client.post(self._delete_url())

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, EntryVisibility.PUBLIC)

    def test_owner_can_view_delete_confirmation_page(self):
        """Verify owner can open delete confirmation UI for their own entry."""
        self.client.force_login(self.owner_user)
        response = self.client.get(self._delete_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete Post")
        self.assertContains(response, "Delete me")

    def test_non_owner_cannot_view_delete_page(self):
        """Verify non-owners cannot access another author's delete page."""
        self.client.force_login(self.other_user)
        response = self.client.get(self._delete_url())

        self.assertEqual(response.status_code, 403)

    def test_non_owner_cannot_submit_delete(self):
        """Verify non-owners cannot submit delete and target entry remains active."""
        self.client.force_login(self.other_user)
        response = self.client.post(self._delete_url())

        self.assertEqual(response.status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, EntryVisibility.PUBLIC)
        self.assertIsNone(self.entry.deleted_at)

    def test_owner_delete_soft_deletes_entry_and_preserves_row(self):
        """Verify owner delete performs soft delete (visibility flag + timestamp) without row removal."""
        self.client.force_login(self.owner_user)
        original_pk = self.entry.pk
        original_serial = self.entry.serial
        original_fqid = self.entry.fqid

        response = self.client.post(self._delete_url())

        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.pk, original_pk)
        self.assertEqual(self.entry.serial, original_serial)
        self.assertEqual(self.entry.fqid, original_fqid)
        self.assertEqual(self.entry.visibility, EntryVisibility.DELETED)
        self.assertIsNotNone(self.entry.deleted_at)

    def test_owner_delete_redirects_to_owner_profile(self):
        """Verify successful delete redirects owner back to their public profile page."""
        self.client.force_login(self.owner_user)
        response = self.client.post(self._delete_url())

        self.assertRedirects(
            response,
            reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}),
        )

    def test_deleted_entry_no_longer_visible_on_owner_profile(self):
        """Verify deleted entry is hidden from owner profile entries list after deletion."""
        self.client.force_login(self.owner_user)
        self.client.post(self._delete_url())

        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}))
        self.assertNotContains(response, "Delete me")

    def test_deleted_entry_no_longer_visible_to_other_local_authors(self):
        """Verify deleted entry is hidden from other local authors visiting the profile."""
        self.client.force_login(self.owner_user)
        self.client.post(self._delete_url())

        self.client.force_login(self.viewer_user)
        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}))
        self.assertNotContains(response, "Delete me")

    def test_delete_other_author_existing_entry_returns_403(self):
        """Verify authorization blocks owner from deleting another author's real existing entry."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._delete_url(author_id=self.other_author.id, serial=self.other_entry.serial)
        )

        self.assertEqual(response.status_code, 403)
        self.other_entry.refresh_from_db()
        self.assertEqual(self.other_entry.visibility, EntryVisibility.PUBLIC)

    def test_delete_other_author_wrong_serial_also_returns_403(self):
        """Verify authorization check runs before serial lookup for other-author delete routes."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._delete_url(author_id=self.other_author.id, serial="does-not-exist")
        )

        self.assertEqual(response.status_code, 403)

    def test_delete_nonexistent_serial_for_owner_returns_404(self):
        """Verify owner gets 404 when deleting unknown serial for their own author id."""
        self.client.force_login(self.owner_user)
        response = self.client.post(self._delete_url(serial="does-not-exist"))

        self.assertEqual(response.status_code, 404)

    def test_delete_unknown_author_id_returns_404(self):
        """Verify delete route returns 404 when author id does not exist."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._delete_url(author_id="00000000-0000-0000-0000-000000000000")
        )

        self.assertEqual(response.status_code, 404)

    def test_deleting_one_entry_does_not_affect_other_entries(self):
        """Verify deleting one owner entry leaves owner's other entries unchanged and visible."""
        second_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/entry-2",
            serial="entry-2",
            author=self.owner_author,
            title="Keep me",
            content="Still current",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        self.client.force_login(self.owner_user)
        self.client.post(self._delete_url(serial=self.entry.serial))

        second_entry.refresh_from_db()
        self.assertEqual(second_entry.visibility, EntryVisibility.PUBLIC)
        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}))
        self.assertContains(response, "Keep me")
        self.assertNotContains(response, "Delete me")
