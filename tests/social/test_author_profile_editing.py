from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author


class AuthorProfileEditingTests(TestCase):
    """US/11"""

    def setUp(self):
        """Create owner and non-owner users/authors used across profile editing tests."""
        self.owner_user = User.objects.create_user(username="owner", password="pass123")
        self.owner_author = Author.objects.get(user=self.owner_user)
        self.owner_author.display_name = "Original Name"
        self.owner_author.description = "Original description"
        self.owner_author.profile_image = "https://example.com/original.png"
        self.owner_author.github = "https://github.com/original"
        self.owner_author.is_local = True
        self.owner_author.save()

        self.other_user = User.objects.create_user(username="other", password="pass123")
        self.other_author = Author.objects.get(user=self.other_user)
        self.other_author.display_name = "Other User"
        self.other_author.is_local = True
        self.other_author.save()

    def _edit_url(self, author):
        """Return profile edit URL for a specific author id."""
        return reverse("public-author-profile-edit-page", kwargs={"author_id": author.id})

    def test_unauthenticated_user_redirected_from_profile_edit_page(self):
        """Verify unauthenticated users are redirected to login when opening profile edit page."""
        response = self.client.get(self._edit_url(self.owner_author))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_owner_can_view_profile_edit_page(self):
        """Verify profile owner can open the edit form page successfully."""
        self.client.force_login(self.owner_user)
        response = self.client.get(self._edit_url(self.owner_author))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit Profile")

    def test_non_owner_cannot_view_profile_edit_page(self):
        """Verify non-owners receive forbidden response when trying to edit another profile."""
        self.client.force_login(self.other_user)
        response = self.client.get(self._edit_url(self.owner_author))

        self.assertEqual(response.status_code, 403)

    def test_owner_can_update_name_description_picture_and_github(self):
        """Verify owner can update all targeted profile fields and data persists after redirect."""
        self.client.force_login(self.owner_user)

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "Updated Name",
                "description": "Updated description",
                "profile_image": "https://images.example.com/new-profile.png",
                "github": "https://github.com/updated-user",
            },
        )

        self.assertRedirects(
            response,
            reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}),
        )
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Updated Name")
        self.assertEqual(self.owner_author.description, "Updated description")
        self.assertEqual(self.owner_author.profile_image, "https://images.example.com/new-profile.png")
        self.assertEqual(self.owner_author.github, "https://github.com/updated-user")

    def test_owner_can_clear_optional_profile_fields(self):
        """Verify owner can clear optional fields (description, profile image, GitHub)."""
        self.client.force_login(self.owner_user)

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "Still Named",
                "description": "",
                "profile_image": "",
                "github": "",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Still Named")
        self.assertEqual(self.owner_author.description, "")
        self.assertEqual(self.owner_author.profile_image, "")
        self.assertEqual(self.owner_author.github, "")

    def test_invalid_github_url_re_renders_form_and_preserves_existing_data(self):
        """Verify invalid GitHub URL fails validation and does not overwrite existing profile values."""
        self.client.force_login(self.owner_user)

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "Attempted Name",
                "description": "Attempted description",
                "profile_image": "https://images.example.com/attempt.png",
                "github": "not-a-valid-url",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Original Name")
        self.assertEqual(self.owner_author.description, "Original description")
        self.assertEqual(self.owner_author.profile_image, "https://example.com/original.png")
        self.assertEqual(self.owner_author.github, "https://github.com/original")

    def test_non_owner_cannot_submit_profile_changes(self):
        """Verify non-owners cannot submit profile updates and original values remain unchanged."""
        self.client.force_login(self.other_user)

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "Hacked Name",
                "description": "Hacked description",
                "profile_image": "https://evil.example.com/hacked.png",
                "github": "https://github.com/hacker",
            },
        )

        self.assertEqual(response.status_code, 403)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Original Name")
        self.assertEqual(self.owner_author.description, "Original description")
        self.assertEqual(self.owner_author.profile_image, "https://example.com/original.png")
        self.assertEqual(self.owner_author.github, "https://github.com/original")

    def test_profile_edit_nonexistent_author_returns_404(self):
        """Verify editing a profile for an unknown author id returns HTTP 404."""
        self.client.force_login(self.owner_user)
        unknown_author_id = "00000000-0000-0000-0000-000000000000"

        response = self.client.get(
            reverse("public-author-profile-edit-page", kwargs={"author_id": unknown_author_id})
        )

        self.assertEqual(response.status_code, 404)

    def test_post_to_nonexistent_author_profile_returns_404(self):
        """Verify posting profile edits to an unknown author id returns HTTP 404."""
        self.client.force_login(self.owner_user)
        unknown_author_id = "00000000-0000-0000-0000-000000000000"

        response = self.client.post(
            reverse("public-author-profile-edit-page", kwargs={"author_id": unknown_author_id}),
            {
                "display_name": "Does Not Matter",
                "description": "No target author",
                "profile_image": "",
                "github": "",
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_profile_edit_form_is_prefilled_with_existing_values(self):
        """Verify GET edit page shows current profile values so owners can modify them safely."""
        self.client.force_login(self.owner_user)

        response = self.client.get(self._edit_url(self.owner_author))

        self.assertContains(response, "value=\"Original Name\"")
        self.assertContains(response, "Original description")
        self.assertContains(response, "value=\"https://example.com/original.png\"")
        self.assertContains(response, "value=\"https://github.com/original\"")

    def test_blank_display_name_is_invalid_and_does_not_persist_changes(self):
        """Verify required display name validation blocks save when blank."""
        self.client.force_login(self.owner_user)

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "",
                "description": "Attempted update",
                "profile_image": "https://images.example.com/new-profile.png",
                "github": "https://github.com/new-user",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Original Name")
        self.assertEqual(self.owner_author.description, "Original description")
        self.assertEqual(self.owner_author.profile_image, "https://example.com/original.png")
        self.assertEqual(self.owner_author.github, "https://github.com/original")

    def test_invalid_profile_image_url_re_renders_form_and_preserves_existing_data(self):
        """Verify invalid profile image URL fails validation and does not overwrite existing data."""
        self.client.force_login(self.owner_user)

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "Attempted Name",
                "description": "Attempted description",
                "profile_image": "not-a-valid-url",
                "github": "https://github.com/updated-user",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Original Name")
        self.assertEqual(self.owner_author.description, "Original description")
        self.assertEqual(self.owner_author.profile_image, "https://example.com/original.png")
        self.assertEqual(self.owner_author.github, "https://github.com/original")

    def test_invalid_urls_for_profile_image_and_github_fail_together(self):
        """Verify both URL fields can fail together and no partial updates are saved."""
        self.client.force_login(self.owner_user)

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "Attempted Name",
                "description": "Attempted description",
                "profile_image": "bad-image-url",
                "github": "bad-github-url",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Original Name")
        self.assertEqual(self.owner_author.description, "Original description")
        self.assertEqual(self.owner_author.profile_image, "https://example.com/original.png")
        self.assertEqual(self.owner_author.github, "https://github.com/original")

    def test_owner_can_submit_http_github_url(self):
        """Verify valid non-HTTPS URL formats accepted by URLField can still be saved."""
        self.client.force_login(self.owner_user)

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "HTTP Github",
                "description": "Uses HTTP URL",
                "profile_image": "https://example.com/ok.png",
                "github": "http://github.com/http-user",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.github, "http://github.com/http-user")

    def test_owner_can_update_only_description_without_changing_other_fields(self):
        """Verify targeted updates preserve untouched fields when existing values are re-posted."""
        self.client.force_login(self.owner_user)

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "Original Name",
                "description": "Only description changed",
                "profile_image": "https://example.com/original.png",
                "github": "https://github.com/original",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Original Name")
        self.assertEqual(self.owner_author.description, "Only description changed")
        self.assertEqual(self.owner_author.profile_image, "https://example.com/original.png")
        self.assertEqual(self.owner_author.github, "https://github.com/original")

    def test_profile_edit_does_not_change_author_identity_fields(self):
        """Verify profile edits do not alter stable identity fields like host, fqid, or web URL."""
        self.client.force_login(self.owner_user)
        original_host = self.owner_author.host
        original_fqid = self.owner_author.fqid
        original_web = self.owner_author.web

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "Identity Safe",
                "description": "Profile fields updated",
                "profile_image": "https://images.example.com/identity-safe.png",
                "github": "https://github.com/identity-safe",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.host, original_host)
        self.assertEqual(self.owner_author.fqid, original_fqid)
        self.assertEqual(self.owner_author.web, original_web)

    def test_profile_page_reflects_updated_profile_fields_after_edit(self):
        """Verify edited profile fields are visible on public profile page after save."""
        self.client.force_login(self.owner_user)

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "Visible Name",
                "description": "Visible description",
                "profile_image": "https://images.example.com/visible.png",
                "github": "https://github.com/visible-user",
            },
        )

        self.assertEqual(response.status_code, 302)
        profile_response = self.client.get(
            reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id})
        )

        self.assertContains(profile_response, "Visible Name")
        self.assertContains(profile_response, "Visible description")
        self.assertContains(profile_response, "https://images.example.com/visible.png")
        self.assertContains(profile_response, "https://github.com/visible-user")

    def test_owner_can_save_very_long_description(self):
        """Verify long text descriptions are accepted and persisted correctly."""
        self.client.force_login(self.owner_user)
        long_description = "A" * 5000

        response = self.client.post(
            self._edit_url(self.owner_author),
            {
                "display_name": "Long Description User",
                "description": long_description,
                "profile_image": "https://example.com/original.png",
                "github": "https://github.com/original",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.description, long_description)
