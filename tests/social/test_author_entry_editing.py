from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from social.models import Author, Entry, EntryContentType, EntryVisibility


class AuthorEntryEditingWorkflowTests(TestCase):
    """US/7"""

    def setUp(self):
        """Create owner/non-owner authors and one baseline entry for edit workflow tests."""
        self.owner_user = User.objects.create_user(username="owner", password="pass123")
        self.other_user = User.objects.create_user(username="other", password="pass123")

        self.owner_author = Author.objects.get(user=self.owner_user)
        self.owner_author.display_name = "Owner"
        self.owner_author.is_local = True
        self.owner_author.save()

        self.other_author = Author.objects.get(user=self.other_user)
        self.other_author.display_name = "Other"
        self.other_author.is_local = True
        self.other_author.save()

        self.entry = Entry.objects.create(
            fqid=f"https://example.com/api/authors/{self.owner_author.id}/posts/entry-1",
            serial="entry-1",
            author=self.owner_author,
            title="Original title",
            content="Original content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

    def _edit_url(self, author_id=None, serial=None):
        """Build the edit URL for a given author/entry pair."""
        return reverse(
            "public-author-post-edit-page",
            kwargs={
                "author_id": author_id or self.owner_author.id,
                "serial": serial or self.entry.serial,
            },
        )

    def test_unauthenticated_user_redirected_from_edit_page(self):
        """Verify unauthenticated GET requests to edit page redirect to login."""
        response = self.client.get(self._edit_url())

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_unauthenticated_user_redirected_from_edit_post_submit(self):
        """Verify unauthenticated POST requests to edit page redirect to login."""
        response = self.client.post(
            self._edit_url(),
            {
                "title": "Should not save",
                "content": "Should not save",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Original title")

    def test_owner_can_view_edit_page(self):
        """Verify entry owner can view the edit page."""
        self.client.force_login(self.owner_user)
        response = self.client.get(self._edit_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit Post")

    def test_non_owner_cannot_view_edit_page(self):
        """Verify non-owners cannot view another author's edit page."""
        self.client.force_login(self.other_user)
        response = self.client.get(self._edit_url())

        self.assertEqual(response.status_code, 403)

    def test_non_owner_cannot_submit_edit(self):
        """Verify non-owners cannot submit edits and original entry is unchanged."""
        self.client.force_login(self.other_user)
        response = self.client.post(
            self._edit_url(),
            {
                "title": "Hacked title",
                "content": "Someone else's edit",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Original title")
        self.assertEqual(self.entry.content, "Original content")

    def test_owner_edit_updates_existing_entry_not_new_entry(self):
        """Verify owner edit updates in-place and does not create a second entry row."""
        self.client.force_login(self.owner_user)
        original_pk = self.entry.pk

        response = self.client.post(
            self._edit_url(),
            {
                "title": "Typo fixed",
                "content": "Corrected content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertRedirects(
            response,
            reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}),
        )
        self.assertEqual(Entry.objects.filter(author=self.owner_author).count(), 1)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.pk, original_pk)
        self.assertEqual(self.entry.title, "Typo fixed")
        self.assertEqual(self.entry.content, "Corrected content")

    def test_edit_form_is_prefilled_with_existing_entry_data(self):
        """Verify GET edit form includes current title/content values for safe editing."""
        self.client.force_login(self.owner_user)
        response = self.client.get(self._edit_url())

        self.assertContains(response, "Original title")
        self.assertContains(response, "Original content")

    def test_owner_can_change_content_type_and_visibility(self):
        """Verify owner can switch content type and visibility during edit."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._edit_url(),
            {
                "title": "Markdown title",
                "content": "# Header",
                "content_type": EntryContentType.MARKDOWN,
                "visibility": EntryVisibility.FRIENDS_ONLY,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.content_type, EntryContentType.MARKDOWN)
        self.assertEqual(self.entry.visibility, EntryVisibility.FRIENDS_ONLY)

    def test_owner_can_change_visibility_to_unlisted(self):
        """Verify owner can set visibility to UNLISTED through edit flow."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._edit_url(),
            {
                "title": "Unlisted title",
                "content": "Unlisted content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.UNLISTED,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, EntryVisibility.UNLISTED)

    def test_owner_can_submit_blank_title_and_content(self):
        """Verify blank title/content are accepted by current model/form settings."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._edit_url(),
            {
                "title": "",
                "content": "",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "")
        self.assertEqual(self.entry.content, "")

    def test_invalid_visibility_choice_does_not_update_entry(self):
        """Verify invalid visibility causes form re-render and no persistence."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._edit_url(),
            {
                "title": "Attempted",
                "content": "Attempted",
                "content_type": EntryContentType.PLAIN,
                "visibility": "NOT_A_VALID_CHOICE",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Original title")
        self.assertEqual(self.entry.visibility, EntryVisibility.PUBLIC)

    def test_invalid_content_type_does_not_update_entry(self):
        """Verify invalid content_type causes form re-render and no persistence."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._edit_url(),
            {
                "title": "Attempted",
                "content": "Attempted",
                "content_type": "application/json",
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Original title")
        self.assertEqual(self.entry.content_type, EntryContentType.PLAIN)

    def test_edit_keeps_serial_and_fqid_stable(self):
        """Verify entry identity fields (serial/fqid) remain stable after edit."""
        self.client.force_login(self.owner_user)
        original_serial = self.entry.serial
        original_fqid = self.entry.fqid

        response = self.client.post(
            self._edit_url(),
            {
                "title": "Updated identity-safe",
                "content": "Updated content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.serial, original_serial)
        self.assertEqual(self.entry.fqid, original_fqid)

    def test_edit_updates_updated_at_timestamp(self):
        """Verify successful edit bumps updated_at timestamp forward."""
        self.client.force_login(self.owner_user)
        before = self.entry.updated_at

        response = self.client.post(
            self._edit_url(),
            {
                "title": "Timestamp update",
                "content": "Timestamp update content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertGreaterEqual(self.entry.updated_at, before)

    def test_successful_edit_redirects_to_owner_profile(self):
        """Verify successful edit redirect target is the owner's public profile page."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._edit_url(),
            {
                "title": "Redirect check",
                "content": "Redirect check content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertRedirects(
            response,
            reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}),
        )

    def test_profile_page_reflects_edited_entry_content(self):
        """Verify profile page displays updated entry title/content after successful edit."""
        self.client.force_login(self.owner_user)
        self.client.post(
            self._edit_url(),
            {
                "title": "Visible updated title",
                "content": "Visible updated content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        response = self.client.get(
            reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id})
        )
        self.assertContains(response, "Visible updated title")
        self.assertContains(response, "Visible updated content")

    def test_edit_nonexistent_entry_returns_404(self):
        """Verify owner receives 404 when serial does not exist for their entries."""
        self.client.force_login(self.owner_user)
        response = self.client.get(self._edit_url(serial="does-not-exist"))

        self.assertEqual(response.status_code, 404)

    def test_post_nonexistent_entry_returns_404(self):
        """Verify owner receives 404 when submitting edit for non-existent serial."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._edit_url(serial="does-not-exist"),
            {
                "title": "No target",
                "content": "No target",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_unknown_author_id_returns_404_for_owner(self):
        """Verify authenticated user gets 404 when author id does not exist."""
        self.client.force_login(self.owner_user)
        response = self.client.get(
            reverse(
                "public-author-post-edit-page",
                kwargs={
                    "author_id": "00000000-0000-0000-0000-000000000000",
                    "serial": self.entry.serial,
                },
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_edit_other_author_entry_returns_403_even_if_serial_exists(self):
        """Verify owner cannot edit another author's entry even when serial exists for that author."""
        other_entry = Entry.objects.create(
            fqid=f"https://example.com/api/authors/{self.other_author.id}/posts/entry-other",
            serial="entry-other",
            author=self.other_author,
            title="Other entry",
            content="Other content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        self.client.force_login(self.owner_user)
        response = self.client.get(
            reverse(
                "public-author-post-edit-page",
                kwargs={"author_id": self.other_author.id, "serial": other_entry.serial},
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_edit_other_author_entry_with_wrong_serial_returns_403(self):
        """Verify authorization check runs before serial lookup for another author's route."""
        self.client.force_login(self.owner_user)
        response = self.client.get(
            reverse(
                "public-author-post-edit-page",
                kwargs={
                    "author_id": self.other_author.id,
                    "serial": "does-not-exist",
                },
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_owner_can_submit_very_long_content(self):
        """Verify long-form content edits are accepted and persisted."""
        self.client.force_login(self.owner_user)
        long_content = "A" * 10000

        response = self.client.post(
            self._edit_url(),
            {
                "title": "Long content",
                "content": long_content,
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.content, long_content)

    def test_edit_preserves_created_author_relationship(self):
        """Verify editing cannot move entry ownership to another author."""
        self.client.force_login(self.owner_user)
        original_author_id = self.entry.author_id

        response = self.client.post(
            self._edit_url(),
            {
                "title": "Ownership safe",
                "content": "Ownership safe content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.author_id, original_author_id)