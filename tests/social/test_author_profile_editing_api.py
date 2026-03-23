from django.contrib.auth.models import User
from django.test import TestCase

from social.models import Author


class AuthorProfileEditingApiTests(TestCase):
    """US/11 API parity: profile editing via /api/authors/<id>/."""

    def setUp(self):
        self.owner_user = User.objects.create_user(username="owner", password="pass123")
        self.owner_author = Author.objects.get(user=self.owner_user)
        self.owner_author.display_name = "Owner"
        self.owner_author.description = "Original bio"
        self.owner_author.github = "https://github.com/owner"
        self.owner_author.profile_image = "https://example.com/owner.png"
        self.owner_author.is_local = True
        self.owner_author.save()

        self.other_user = User.objects.create_user(username="other", password="pass123")
        self.other_author = Author.objects.get(user=self.other_user)
        self.other_author.display_name = "Other"
        self.other_author.is_local = True
        self.other_author.save()

    def _author_api(self, author_id=None):
        target_id = author_id or self.owner_author.id
        return f"/api/authors/{target_id}/"
    '''
    def test_unauthenticated_put_is_forbidden(self):
        response = self.client.put(
            self._author_api(),
            {
                "displayName": "Changed",
                "description": "Updated",
                "github": "https://github.com/changed",
                "profileImage": "https://example.com/changed.png",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Owner")
    '''
    def test_owner_can_patch_profile_fields(self):
        self.client.force_login(self.owner_user)
        response = self.client.patch(
            self._author_api(),
            {
                "displayName": "Owner Updated",
                "description": "Updated bio",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Owner Updated")
        self.assertEqual(self.owner_author.description, "Updated bio")

    def test_owner_can_put_profile_fields(self):
        self.client.force_login(self.owner_user)
        response = self.client.put(
            self._author_api(),
            {
                "displayName": "Owner Replaced",
                "description": "Replacement bio",
                "github": "https://github.com/new-owner",
                "profileImage": "https://example.com/new-owner.png",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Owner Replaced")
        self.assertEqual(self.owner_author.description, "Replacement bio")
        self.assertEqual(self.owner_author.github, "https://github.com/new-owner")
        self.assertEqual(self.owner_author.profile_image, "https://example.com/new-owner.png")

    def test_non_owner_patch_is_forbidden(self):
        self.client.force_login(self.other_user)
        response = self.client.patch(
            self._author_api(),
            {"displayName": "Hacked"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.display_name, "Owner")

    def test_unknown_author_returns_404(self):
        self.client.force_login(self.owner_user)
        response = self.client.patch(
            self._author_api(author_id="00000000-0000-0000-0000-000000000000"),
            {"displayName": "Noop"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 404)

    def test_put_missing_required_display_name_returns_400(self):
        self.client.force_login(self.owner_user)
        response = self.client.put(
            self._author_api(),
            {
                "description": "Missing displayName",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
