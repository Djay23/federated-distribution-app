from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from social.models import Author
from django.test import RequestFactory

class ApprovalFlowTests(TestCase):
    def test_register_creates_inactive_user_and_no_author(self):
        payload = {
            "username": "pendinguser",
            "email": "pending@example.com",
            "first_name": "Pending",
            "last_name": "User",
            "password": "Testpassword123!!",
            "password_confirm": "Testpassword123!!",
}

        resp = self.client.post(reverse("register"), data=payload, follow=True)

        user = User.objects.get(username="pendinguser")
        self.assertFalse(user.is_active)

        #author shouldnt be created until admin approves
        self.assertFalse(Author.objects.filter(user=user).exists())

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
        self.assertEqual(author.display_name, "Pending User")
        self.assertTrue(author.is_local)