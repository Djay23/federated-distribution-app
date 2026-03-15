from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from social.models import Author
from django.test import RequestFactory

class ApprovalFlowTests(TestCase):
    """
    Tests for US # 51
    As a node admin, I want to be able to allow users to sign-up but require my approval to complete sign-up and use my node, so that I can prevent unwanted users and spambots.
    """
    def test_inactive_user_blocked_from_home(self):
        #make an inactive user
        User.objects.create_user(
            username="pendinguser",
            password="Testpassword123!!",
            is_active=False,
        )

        #attempt to login with that user
        login_response = self.client.post(
            reverse("login_page"),
            data={
                "username": "pendinguser",
                "password": "Testpassword123!!",
            },
            follow=True,
        )

        # assert that the user is not authenticated
        self.assertFalse(login_response.wsgi_request.user.is_authenticated)

        #assert that the pending message appears
        self.assertContains(login_response, "pending")

        #ensure that user cannot access the home page if they aren't approved
        home_response = self.client.get(reverse("home"))

        #on failure they are redirected to the home page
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