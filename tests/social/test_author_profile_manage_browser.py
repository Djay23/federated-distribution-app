from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from social.models import Author

class AuthorProfileManageBrowserTests(TestCase):
    """
    Tests for User Story: "As an author, I want to be able to use my web browser to
    manage my profile, so I don't have to use a clunky API."
    """

    def setUp(self):
        """Create Author A and Author B for the tests."""
        # Author A (Logged in user)
        self.user_a = User.objects.create_user(username="author_a", password="password123")
        self.author_a = Author.objects.get(user=self.user_a)
        self.author_a.display_name = "Original Name A"
        self.author_a.description = "Original description A"
        self.author_a.github = "https://github.com/original-a"
        self.author_a.is_local = True
        self.author_a.save()

        # Author B (Another user)
        self.user_b = User.objects.create_user(username="author_b", password="password123")
        self.author_b = Author.objects.get(user=self.user_b)
        self.author_b.display_name = "Original Name B"
        self.author_b.description = "Original description B"
        self.author_b.is_local = True
        self.author_b.save()

        self.api_client = APIClient()

    def _edit_url(self, author):
        """Helper to get the profile edit URL for a specific author."""
        return reverse("public-author-profile-edit-page", kwargs={"author_id": author.id})

    def test_author_can_open_profile_edit_page_in_browser(self):
        """Verify the logged-in author can GET their profile edit page and see the form."""
        self.client.force_login(self.user_a)
        response = self.client.get(self._edit_url(self.author_a))

        self.assertEqual(response.status_code, 200)
        # Verify the form fields exist in the HTML response
        self.assertContains(response, 'name="display_name"', msg_prefix="Edit form missing display_name field")
        self.assertContains(response, 'name="github"', msg_prefix="Edit form missing github field")
        self.assertContains(response, 'name="description"', msg_prefix="Edit form missing description field")

    def test_author_can_update_profile_via_browser_post(self):
        """Verify the logged-in author can update their profile via POST and changes reflect in DB."""
        self.client.force_login(self.user_a)

        updated_data = {
            "display_name": "Updated Name A",
            "description": "Updated description A",
            "github": "https://github.com/updated-a",
            "profile_image": "https://example.com/updated.png"
        }

        response = self.client.post(self._edit_url(self.author_a), updated_data)

        # Assuming it redirects back to the profile page on success
        self.assertRedirects(
            response,
            reverse("public-author-profile-page", kwargs={"author_id": self.author_a.id}),
        )

        # Verify DB changes
        self.author_a.refresh_from_db()
        self.assertEqual(self.author_a.display_name, updated_data["display_name"])
        self.assertEqual(self.author_a.description, updated_data["description"])
        self.assertEqual(self.author_a.github, updated_data["github"])
        self.assertEqual(self.author_a.profile_image, updated_data["profile_image"])

    def test_profile_updated_in_browser_is_reflected_in_api(self):
        """Verify updates made via the browser form are visible in the API profile response."""
        self.client.force_login(self.user_a)

        # 1. POST updates via browser
        updated_data = {
            "display_name": "API Verifiable Name",
            "description": "API Verifiable Description",
            "github": "https://github.com/api-verified-a",
            "profile_image": "https://example.com/api-verified.png"
        }
        self.client.post(self._edit_url(self.author_a), updated_data)

        # 2. Call the author profile API endpoint for Author A
        api_url = reverse("author-detail", kwargs={"id": self.author_a.id})
        self.api_client.force_login(self.user_a)
        api_response = self.api_client.get(api_url)

        self.assertEqual(api_response.status_code, 200)
        json_data = api_response.json()

        # 3. Assert JSON reflects the submitted values
        self.assertEqual(json_data.get("displayName"), updated_data["display_name"])
        self.assertEqual(json_data.get("github"), updated_data["github"])
        self.assertEqual(json_data.get("profileImage"), updated_data["profile_image"])

    def test_author_cannot_edit_another_authors_profile_in_browser(self):
        """Verify Author A gets a 403 Forbidden when trying to access Author B's edit page."""
        self.client.force_login(self.user_a)

        # Try to GET Author B's edit page
        get_response = self.client.get(self._edit_url(self.author_b))
        self.assertEqual(get_response.status_code, 403)

        # Try to POST changes to Author B's profile
        post_response = self.client.post(
            self._edit_url(self.author_b),
            {"display_name": "Hacked Name"}
        )
        self.assertEqual(post_response.status_code, 403)

        # Ensure DB unchanged
        self.author_b.refresh_from_db()
        self.assertEqual(self.author_b.display_name, "Original Name B")

    def test_anonymous_user_cannot_access_profile_edit_page(self):
        """Verify unauthenticated users are redirected to login."""
        # Ensure we are logged out
        self.client.logout()
        
        response = self.client.get(self._edit_url(self.author_a))
        
        # Expecting a 302 redirect to the login page
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith("/login/"))
