from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author, Entry, EntryContentType, EntryVisibility


class AuthorEntryImpersonationProtectionTests(TestCase):
    """US #20: other authors cannot modify my entries (impersonation prevention)."""

    def setUp(self):
        """Create owner/attacker authors and a baseline entry targeted by protection tests."""
        self.owner_user = User.objects.create_user(username="owner", password="pass123")
        self.owner_author = Author.objects.get(user=self.owner_user)
        self.owner_author.display_name = "Owner"
        self.owner_author.is_local = True
        self.owner_author.save()

        self.attacker_user = User.objects.create_user(username="attacker", password="pass123")
        self.attacker_author = Author.objects.get(user=self.attacker_user)
        self.attacker_author.display_name = "Attacker"
        self.attacker_author.is_local = True
        self.attacker_author.save()

        self.owner_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/owner-1",
            serial="owner-1",
            author=self.owner_author,
            title="Owner title",
            content="Owner content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

    def _web_edit_url(self):
        """Return web edit URL for the owner entry."""
        return reverse(
            "public-author-post-edit-page",
            kwargs={"author_id": self.owner_author.id, "serial": self.owner_entry.serial},
        )

    def _web_delete_url(self):
        """Return web delete URL for the owner entry."""
        return reverse(
            "public-author-post-delete-page",
            kwargs={"author_id": self.owner_author.id, "serial": self.owner_entry.serial},
        )

    def _web_create_url(self):
        """Return web create URL for owner profile."""
        return reverse(
            "public-author-post-create-page",
            kwargs={"author_id": self.owner_author.id},
        )

    def _api_entry_url(self):
        """Return API entry detail URL for owner entry."""
        return f"/api/authors/{self.owner_author.id}/posts/{self.owner_entry.serial}/"

    def _api_collection_url(self):
        """Return API entry collection URL for owner author."""
        return f"/api/authors/{self.owner_author.id}/posts/"

    def test_attacker_cannot_open_owners_web_edit_page(self):
        """Verify attacker is blocked (403) from opening owner's edit page."""
        self.client.force_login(self.attacker_user)
        response = self.client.get(self._web_edit_url())

        self.assertEqual(response.status_code, 403)

    def test_attacker_cannot_submit_owners_web_edit(self):
        """Verify attacker cannot submit edit form for owner's entry and data remains unchanged."""
        self.client.force_login(self.attacker_user)
        response = self.client.post(
            self._web_edit_url(),
            {
                "title": "Hacked title",
                "content": "Hacked content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 403)
        self.owner_entry.refresh_from_db()
        self.assertEqual(self.owner_entry.title, "Owner title")
        self.assertEqual(self.owner_entry.content, "Owner content")

    def test_attacker_cannot_open_owners_web_delete_page(self):
        """Verify attacker cannot access owner's delete confirmation page."""
        self.client.force_login(self.attacker_user)
        response = self.client.get(self._web_delete_url())

        self.assertEqual(response.status_code, 403)

    def test_attacker_cannot_submit_owners_web_delete(self):
        """Verify attacker cannot delete owner's entry through web flow."""
        self.client.force_login(self.attacker_user)
        response = self.client.post(self._web_delete_url())

        self.assertEqual(response.status_code, 403)
        self.owner_entry.refresh_from_db()
        self.assertEqual(self.owner_entry.visibility, EntryVisibility.PUBLIC)
        self.assertIsNone(self.owner_entry.deleted_at)

    def test_attacker_cannot_create_entry_under_owners_web_profile(self):
        """Verify attacker cannot create posts under another author's profile in web create flow."""
        self.client.force_login(self.attacker_user)
        response = self.client.post(
            self._web_create_url(),
            {
                "title": "Impersonated create",
                "content": "Should not exist",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Entry.objects.filter(author=self.owner_author).count(), 1)

    def test_attacker_cannot_update_owner_entry_via_api_put(self):
        """Verify attacker cannot update owner entry through API PUT."""
        self.client.force_login(self.attacker_user)
        response = self.client.put(
            self._api_entry_url(),
            {
                "title": "API hacked",
                "content": "API hacked content",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.owner_entry.refresh_from_db()
        self.assertEqual(self.owner_entry.title, "Owner title")
        self.assertEqual(self.owner_entry.content, "Owner content")

    def test_attacker_cannot_update_owner_entry_via_api_patch(self):
        """Verify attacker cannot partially update owner entry through API PATCH."""
        self.client.force_login(self.attacker_user)
        response = self.client.patch(
            self._api_entry_url(),
            {"title": "Patched by attacker"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.owner_entry.refresh_from_db()
        self.assertEqual(self.owner_entry.title, "Owner title")

    def test_attacker_cannot_delete_owner_entry_via_api(self):
        """Verify attacker cannot delete owner entry through API DELETE."""
        self.client.force_login(self.attacker_user)
        response = self.client.delete(self._api_entry_url())

        self.assertEqual(response.status_code, 403)
        self.owner_entry.refresh_from_db()
        self.assertEqual(self.owner_entry.visibility, EntryVisibility.PUBLIC)
        self.assertIsNone(self.owner_entry.deleted_at)

    def test_attacker_cannot_create_owner_entry_via_api(self):
        """Verify attacker cannot create an entry inside another author's API collection."""
        self.client.force_login(self.attacker_user)
        response = self.client.post(
            self._api_collection_url(),
            {
                "title": "API impersonation",
                "content": "Should not be created",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Entry.objects.filter(author=self.owner_author).count(), 1)

    def test_owner_can_still_modify_own_entry_as_control(self):
        """Verify owner remains authorized to edit own entry (control case)."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._web_edit_url(),
            {
                "title": "Owner updated",
                "content": "Owner updated content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.owner_entry.refresh_from_db()
        self.assertEqual(self.owner_entry.title, "Owner updated")
        self.assertEqual(self.owner_entry.content, "Owner updated content")
