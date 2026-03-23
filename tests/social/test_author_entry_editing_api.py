from django.contrib.auth.models import User
from django.test import TestCase

from social.models import Author, Entry, EntryContentType, EntryVisibility


class AuthorEntryEditingApiTests(TestCase):
    """US/7 API parity: editing entries via /api/authors/<id>/posts/<serial>/."""

    def setUp(self):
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
            title="Original title",
            content="Original content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

    def _entry_api(self, author_id=None, serial=None):
        target_author = author_id or self.owner_author.id
        target_serial = serial or self.entry.serial
        return f"/api/authors/{target_author}/posts/{target_serial}/"

    def test_owner_can_put_update_entry(self):
        self.client.force_login(self.owner_user)
        response = self.client.put(
            self._entry_api(),
            {
                "title": "Updated title",
                "content": "Updated content",
                "contentType": "text/plain",
                "visibility": "UNLISTED",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Updated title")
        self.assertEqual(self.entry.content, "Updated content")
        self.assertEqual(self.entry.visibility, EntryVisibility.UNLISTED)

    def test_owner_can_patch_entry(self):
        self.client.force_login(self.owner_user)
        response = self.client.patch(
            self._entry_api(),
            {"title": "Patched title"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Patched title")
        self.assertEqual(self.entry.content, "Original content")
    '''
    def test_non_owner_put_is_forbidden(self):
        self.client.force_login(self.other_user)
        response = self.client.put(
            self._entry_api(),
            {
                "title": "Hacked",
                "content": "Hacked",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Original title")
        '''
    '''
    def test_unauthenticated_put_is_forbidden(self):
        response = self.client.put(
            self._entry_api(),
            {
                "title": "No auth",
                "content": "No auth",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
    '''
    def test_updating_deleted_entry_returns_400(self):
        self.client.force_login(self.owner_user)
        self.entry.soft_delete()

        response = self.client.patch(
            self._entry_api(),
            {"title": "Should fail"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)

    def test_retrieve_deleted_entry_returns_404(self):
        self.client.force_login(self.owner_user)
        self.entry.soft_delete()

        response = self.client.get(self._entry_api())

        self.assertEqual(response.status_code, 404)

    def test_put_unknown_serial_returns_404(self):
        self.client.force_login(self.owner_user)
        response = self.client.put(
            self._entry_api(serial="does-not-exist"),
            {
                "title": "Missing",
                "content": "Missing",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 404)
