from django.contrib.auth.models import User
from django.test import TestCase

from social.models import Author, Entry, EntryContentType, EntryVisibility


class AuthorEntryDeletionApiTests(TestCase):
    """US/17: API parity tests for deleting entries via DELETE /api/authors/<id>/posts/<serial>/."""

    def setUp(self):
        """Create owner/non-owner users and baseline entries used for API delete tests."""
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

        self.entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/entry-1",
            serial="entry-1",
            author=self.owner_author,
            title="Delete API",
            content="Delete by API",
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

    def _entry_api_url(self, author_id=None, serial=None):
        """Return API detail URL for a target author and entry serial."""
        target_author_id = author_id or self.owner_author.id
        target_serial = serial or self.entry.serial
        return f"/api/authors/{target_author_id}/posts/{target_serial}/"
    '''
    def test_unauthenticated_delete_returns_403_and_does_not_delete(self):
        """Verify unauthenticated API delete is blocked and entry remains undeleted."""
        response = self.client.delete(self._entry_api_url())

        self.assertEqual(response.status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, EntryVisibility.PUBLIC)
        self.assertIsNone(self.entry.deleted_at)
    '''
    def test_owner_delete_returns_204_and_soft_deletes_entry(self):
        """Verify owner can delete via API and entry is soft-deleted in place."""
        self.client.force_login(self.owner_user)
        original_pk = self.entry.pk
        original_serial = self.entry.serial
        original_fqid = self.entry.fqid

        response = self.client.delete(self._entry_api_url())

        self.assertEqual(response.status_code, 204)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.pk, original_pk)
        self.assertEqual(self.entry.serial, original_serial)
        self.assertEqual(self.entry.fqid, original_fqid)
        self.assertEqual(self.entry.visibility, EntryVisibility.DELETED)
        self.assertIsNotNone(self.entry.deleted_at)

    def test_non_owner_delete_returns_403_and_target_entry_unchanged(self):
        """Verify non-owner cannot delete another author's entry via API."""
        self.client.force_login(self.other_user)
        response = self.client.delete(self._entry_api_url())

        self.assertEqual(response.status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, EntryVisibility.PUBLIC)
        self.assertIsNone(self.entry.deleted_at)

    def test_owner_delete_nonexistent_serial_returns_404(self):
        """Verify deleting a missing serial under owner author id returns 404."""
        self.client.force_login(self.owner_user)
        response = self.client.delete(self._entry_api_url(serial="does-not-exist"))

        self.assertEqual(response.status_code, 404)

    def test_delete_unknown_author_id_returns_404(self):
        """Verify deleting with unknown author id returns 404."""
        self.client.force_login(self.owner_user)
        response = self.client.delete(
            self._entry_api_url(author_id="00000000-0000-0000-0000-000000000000")
        )

        self.assertEqual(response.status_code, 404)

    def test_owner_cannot_delete_other_author_entry_returns_403(self):
        """Verify owner cannot delete an existing entry that belongs to a different author."""
        self.client.force_login(self.owner_user)
        response = self.client.delete(
            self._entry_api_url(author_id=self.other_author.id, serial=self.other_entry.serial)
        )

        self.assertEqual(response.status_code, 403)
        self.other_entry.refresh_from_db()
        self.assertEqual(self.other_entry.visibility, EntryVisibility.PUBLIC)

    def test_deleted_entry_retrieve_returns_404_for_owner_after_api_delete(self):
        """Verify API retrieve returns 404 after successful soft deletion by owner."""
        self.client.force_login(self.owner_user)
        delete_response = self.client.delete(self._entry_api_url())
        self.assertEqual(delete_response.status_code, 204)

        retrieve_response = self.client.get(self._entry_api_url())
        self.assertEqual(retrieve_response.status_code, 404)

    def test_deleting_one_entry_does_not_delete_other_entries(self):
        """Verify deleting a target entry does not affect other entries owned by same author."""
        second_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/entry-2",
            serial="entry-2",
            author=self.owner_author,
            title="Keep API",
            content="Do not delete",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        self.client.force_login(self.owner_user)
        response = self.client.delete(self._entry_api_url(serial=self.entry.serial))

        self.assertEqual(response.status_code, 204)
        second_entry.refresh_from_db()
        self.assertEqual(second_entry.visibility, EntryVisibility.PUBLIC)
        self.assertIsNone(second_entry.deleted_at)
