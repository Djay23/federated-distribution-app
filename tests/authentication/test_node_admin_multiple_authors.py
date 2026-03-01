from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase
from django.urls import reverse

from authentication.admin import approve_users
from social.models import Author, Entry, EntryContentType, EntryVisibility


class NodeAdminMultipleAuthorsTests(TestCase):
    """US:3"""

    def setUp(self):
        """Create reusable request factory and baseline pending users for admin approval flows."""
        self.request_factory = RequestFactory()

        self.pending_user_1 = User.objects.create_user(
            username="pending_alice",
            password="pass123",
            first_name="Alice",
            last_name="AdminApproved",
            is_active=False,
        )
        self.pending_user_2 = User.objects.create_user(
            username="pending_bob",
            password="pass123",
            first_name="Bob",
            last_name="Builder",
            is_active=False,
        )
        self.pending_user_3 = User.objects.create_user(
            username="pending_charlie",
            password="pass123",
            is_active=False,
        )

    def test_admin_can_approve_multiple_users_in_one_action(self):
        """Verify one admin approval action activates multiple users and ensures each has an Author profile."""
        queryset = User.objects.filter(pk__in=[
            self.pending_user_1.pk,
            self.pending_user_2.pk,
            self.pending_user_3.pk,
        ])
        request = self.request_factory.get("/admin/")

        approve_users(None, request, queryset)

        self.pending_user_1.refresh_from_db()
        self.pending_user_2.refresh_from_db()
        self.pending_user_3.refresh_from_db()

        self.assertTrue(self.pending_user_1.is_active)
        self.assertTrue(self.pending_user_2.is_active)
        self.assertTrue(self.pending_user_3.is_active)

        self.assertTrue(Author.objects.filter(user=self.pending_user_1).exists())
        self.assertTrue(Author.objects.filter(user=self.pending_user_2).exists())
        self.assertTrue(Author.objects.filter(user=self.pending_user_3).exists())

    def test_admin_approval_is_idempotent_for_users_with_existing_authors(self):
        """Verify approving the same users again does not create duplicate Author profiles."""
        alice_author_before = Author.objects.get(user=self.pending_user_1)
        bob_author_before = Author.objects.get(user=self.pending_user_2)

        queryset = User.objects.filter(pk__in=[self.pending_user_1.pk, self.pending_user_2.pk])
        request = self.request_factory.get("/admin/")

        approve_users(None, request, queryset)
        approve_users(None, request, queryset)

        alice_author_after = Author.objects.get(user=self.pending_user_1)
        bob_author_after = Author.objects.get(user=self.pending_user_2)

        self.assertEqual(alice_author_before.pk, alice_author_after.pk)
        self.assertEqual(bob_author_before.pk, bob_author_after.pk)
        self.assertEqual(Author.objects.filter(user=self.pending_user_1).count(), 1)
        self.assertEqual(Author.objects.filter(user=self.pending_user_2).count(), 1)

    def test_node_lists_multiple_local_authors_in_authors_api(self):
        """Verify authors API returns multiple local authors hosted on this node."""
        # Ensure users are active to model a normal hosted community.
        self.pending_user_1.is_active = True
        self.pending_user_1.save(update_fields=["is_active"])
        self.pending_user_2.is_active = True
        self.pending_user_2.save(update_fields=["is_active"])

        author_1 = Author.objects.get(user=self.pending_user_1)
        author_1.display_name = "Alice Hosted"
        author_1.save()

        author_2 = Author.objects.get(user=self.pending_user_2)
        author_2.display_name = "Bob Hosted"
        author_2.save()

        remote_author = Author.objects.create(
            user=None,
            display_name="Remote Not Hosted",
            is_local=False,
        )

        response = self.client.get("/api/authors/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["type"], "authors")

        display_names = {item["displayName"] for item in response.data["authors"]}
        self.assertIn("Alice Hosted", display_names)
        self.assertIn("Bob Hosted", display_names)
        self.assertNotIn(remote_author.display_name, display_names)

    def test_each_hosted_author_has_unique_shareable_profile_url(self):
        """Verify each local author gets a unique public profile URL that can be opened by visitors."""
        author_1 = Author.objects.get(user=self.pending_user_1)
        author_2 = Author.objects.get(user=self.pending_user_2)

        profile_url_1 = reverse("public-author-profile-page", kwargs={"author_id": author_1.id})
        profile_url_2 = reverse("public-author-profile-page", kwargs={"author_id": author_2.id})

        self.assertNotEqual(profile_url_1, profile_url_2)

        response_1 = self.client.get(profile_url_1)
        response_2 = self.client.get(profile_url_2)

        self.assertEqual(response_1.status_code, 200)
        self.assertEqual(response_2.status_code, 200)

    def test_multiple_authors_can_publish_entries_without_url_collisions(self):
        """Verify different hosted authors can publish entries with same serial while keeping unique entry URLs."""
        author_1 = Author.objects.get(user=self.pending_user_1)
        author_2 = Author.objects.get(user=self.pending_user_2)

        entry_1 = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{author_1.id}/posts/shared-serial",
            serial="shared-serial",
            author=author_1,
            title="Author one post",
            content="A1",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        entry_2 = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{author_2.id}/posts/shared-serial",
            serial="shared-serial",
            author=author_2,
            title="Author two post",
            content="A2",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        self.assertEqual(entry_1.serial, entry_2.serial)
        self.assertNotEqual(entry_1.author_id, entry_2.author_id)
        self.assertNotEqual(entry_1.fqid, entry_2.fqid)

    def test_each_hosted_author_has_node_scoped_identity_fields(self):
        """Verify hosted authors all get node-scoped host/fqid/web identity values for consistency."""
        author_1 = Author.objects.get(user=self.pending_user_1)
        author_2 = Author.objects.get(user=self.pending_user_2)

        self.assertEqual(author_1.host, "http://localhost:8000/api/")
        self.assertEqual(author_2.host, "http://localhost:8000/api/")
        self.assertEqual(author_1.fqid, f"http://localhost:8000/api/authors/{author_1.id}")
        self.assertEqual(author_2.fqid, f"http://localhost:8000/api/authors/{author_2.id}")
        self.assertEqual(author_1.web, f"http://localhost:8000/authors/{author_1.id}")
        self.assertEqual(author_2.web, f"http://localhost:8000/authors/{author_2.id}")
