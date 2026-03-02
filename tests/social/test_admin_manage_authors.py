from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author


class NodeAdminManageAuthorsTests(TestCase):
    """User Story: Node admin can add/modify/delete authors via Django admin."""

    def setUp(self):
        # Node admin (superuser)
        self.admin_user = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="pass123",
        )

        # Regular user (not admin)
        self.regular_user = User.objects.create_user(
            username="regular",
            password="pass123",
        )

        # Existing author to modify/delete
        self.target_user = User.objects.create_user(username="target", password="pass123")
        self.target_author = Author.objects.get(user=self.target_user)
        self.target_author.display_name = "Target Author"
        self.target_author.is_local = True
        self.target_author.save()

    def test_admin_can_add_author(self):
        self.client.force_login(self.admin_user)

        add_url = reverse("admin:social_author_add")

        post_data = {
            "display_name": "New Remote Author",
            "is_local": False,
            "created_at_0": "2025-01-01",
            "created_at_1": "12:00:00",
        }

        resp = self.client.post(add_url, post_data)
        self.assertEqual(resp.status_code, 302)  # admin redirects on success

        self.assertTrue(Author.objects.filter(display_name="New Remote Author").exists())
        created = Author.objects.get(display_name="New Remote Author")
        self.assertFalse(created.is_local)
        self.assertIsNone(created.user)

    def test_admin_can_modify_author(self):
        self.client.force_login(self.admin_user)

        change_url = reverse("admin:social_author_change", args=[self.target_author.id])

        post_data = {
            "user": self.target_user.id,
            "display_name": "Updated Name",
            "is_local": True,
            "created_at_0": "2025-01-01",
            "created_at_1": "12:00:00",
        }

        resp = self.client.post(change_url, post_data)
        self.assertEqual(resp.status_code, 302)

        self.target_author.refresh_from_db()
        self.assertEqual(self.target_author.display_name, "Updated Name")

    def test_admin_can_delete_author(self):
        self.client.force_login(self.admin_user)

        delete_url = reverse("admin:social_author_delete", args=[self.target_author.id])

        # admin delete is a confirmation form; you must POST {"post": "yes"}
        resp = self.client.post(delete_url, {"post": "yes"})
        self.assertEqual(resp.status_code, 302)

        self.assertFalse(Author.objects.filter(id=self.target_author.id).exists())

    def test_non_admin_cannot_access_admin_author_pages(self):
        self.client.force_login(self.regular_user)

        add_url = reverse("admin:social_author_add")
        change_url = reverse("admin:social_author_change", args=[self.target_author.id])
        delete_url = reverse("admin:social_author_delete", args=[self.target_author.id])

        # Non-admin usually gets redirected to /admin/login/
        r1 = self.client.get(add_url)
        r2 = self.client.get(change_url)
        r3 = self.client.get(delete_url)

        self.assertEqual(r1.status_code, 302)
        self.assertEqual(r2.status_code, 302)
        self.assertEqual(r3.status_code, 302)
        self.assertIn("/admin/login/", r1.url)
