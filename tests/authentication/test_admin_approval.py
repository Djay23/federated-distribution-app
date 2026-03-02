from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from social.models import Author
from django.test import RequestFactory

class ApprovalFlowTests(TestCase):

    def test_inactive_user_blocked_from_home(self):
        # Create inactive user
        User.objects.create_user(
            username="pendinguser",
            password="Testpassword123!!",
            is_active=False,
        )

        # Attempt login (should fail)
        login_response = self.client.post(
            reverse("login_page"),
            data={
                "username": "pendinguser",
                "password": "Testpassword123!!",
            },
            follow=True,
        )

        # Ensure not authenticated
        self.assertFalse(login_response.wsgi_request.user.is_authenticated)

        # Ensure some pending approval message appears
        self.assertContains(login_response, "pending")

        # Try to access home directly
        home_response = self.client.get(reverse("home"))

        # Should redirect to login page
        self.assertEqual(home_response.status_code, 302)
        self.assertIn(reverse("login_page"), home_response.url)

    def test_inactive_user_cannot_login(self):
        User.objects.create_user(
            username="pendinguser",
            password="Testpassword123!!",
            is_active=False,
        )

        resp = self.client.post(
            reverse("login_page"),
            data={"username": "pendinguser", "password": "Testpassword123!!"},
            follow=True,
        )

        self.assertContains(resp, "pending")
        self.assertFalse(resp.wsgi_request.user.is_authenticated)

    def test_admin_approval_creates_author_and_activates(self):
        user = User.objects.create_user(
            username="pendinguser",
            password="Testpassword123!!",
            first_name="Pending",
            last_name="User",
            is_active=False,
        )

        from authentication.admin import approve_users

        rf = RequestFactory()#creates a request which is needed by the admin action
        request = rf.get("/admin/")
        qs = User.objects.filter(pk=user.pk)

        approve_users(None, request, qs)

        user.refresh_from_db()
        self.assertTrue(user.is_active)

        author = Author.objects.get(user=user)
        self.assertEqual(author.display_name, "pendinguser")
        self.assertTrue(author.is_local)