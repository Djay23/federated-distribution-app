from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from social.models import Author, Entry, EntryContentType, EntryVisibility


class IdentityConsistencyTests(TestCase):
    """US/2"""

    def setUp(self):
        """Create baseline local authors and one entry used by identity tests."""
        self.owner_user = User.objects.create_user(username="owner", password="pass123")
        self.owner_author = Author.objects.get(user=self.owner_user)
        self.owner_author.display_name = "Owner"
        self.owner_author.is_local = True
        self.owner_author.save()

        self.other_user = User.objects.create_user(username="other", password="pass123")
        self.other_author = Author.objects.get(user=self.other_user)
        self.other_author.display_name = "Other"
        self.other_author.is_local = True
        self.other_author.save()

        self.entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/entry-1",
            serial="entry-1",
            author=self.owner_author,
            title="Original",
            content="Original content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

    def test_local_author_autofills_identity_fields(self):
        """Verify local author automatically gets predictable host/fqid/web URL values."""
        self.assertEqual(self.owner_author.host, "http://localhost:8000/api/")
        self.assertEqual(self.owner_author.fqid, f"http://localhost:8000/api/authors/{self.owner_author.id}")
        self.assertEqual(self.owner_author.web, f"http://localhost:8000/authors/{self.owner_author.id}")

    def test_local_author_identity_fields_stay_stable_on_profile_updates(self):
        """Verify editing profile fields does not change canonical author identity URLs."""
        original_fqid = self.owner_author.fqid
        original_host = self.owner_author.host
        original_web = self.owner_author.web

        self.owner_author.display_name = "Owner Updated"
        self.owner_author.description = "New bio"
        self.owner_author.save()

        self.owner_author.refresh_from_db()
        self.assertEqual(self.owner_author.fqid, original_fqid)
        self.assertEqual(self.owner_author.host, original_host)
        self.assertEqual(self.owner_author.web, original_web)

    def test_local_author_keeps_custom_identity_fields_if_pre_set(self):
        """Verify custom pre-set identity URLs are preserved and not overwritten by save logic."""
        custom_user = User.objects.create_user(username="custom", password="pass123")
        custom_author = Author.objects.get(user=custom_user)
        custom_author.fqid = "https://custom.example/api/authors/custom-id"
        custom_author.host = "https://custom.example/api/"
        custom_author.web = "https://custom.example/authors/custom-id"
        custom_author.save()

        custom_author.display_name = "Custom Updated"
        custom_author.save()
        custom_author.refresh_from_db()

        self.assertEqual(custom_author.fqid, "https://custom.example/api/authors/custom-id")
        self.assertEqual(custom_author.host, "https://custom.example/api/")
        self.assertEqual(custom_author.web, "https://custom.example/authors/custom-id")

    def test_remote_author_does_not_autofill_local_identity_fields(self):
        """Verify remote authors do not get local-node host/fqid/web values auto-generated."""
        remote_author = Author.objects.create(
            user=None,
            display_name="Remote",
            is_local=False,
        )

        self.assertEqual(remote_author.host, "")
        self.assertIsNone(remote_author.fqid)
        self.assertEqual(remote_author.web, "")

    @override_settings(BASE_URL="http://example-node.test/")
    def test_author_identity_uses_base_url_without_double_slashes(self):
        """Verify BASE_URL trailing slash is normalized when generating author identity URLs."""
        user = User.objects.create_user(username="normalized", password="pass123")
        author = Author.objects.get(user=user)

        self.assertEqual(author.host, "http://example-node.test/api/")
        self.assertEqual(author.fqid, f"http://example-node.test/api/authors/{author.id}")
        self.assertEqual(author.web, f"http://example-node.test/authors/{author.id}")

    def test_create_post_generates_predictable_entry_fqid_shape(self):
        """Verify creating an entry uses predictable node/author URL structure plus generated serial."""
        self.client.force_login(self.owner_user)

        response = self.client.post(
            reverse("public-author-post-create-page", kwargs={"author_id": self.owner_author.id}),
            {
                "title": "New post",
                "content": "Some content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        created = Entry.objects.filter(author=self.owner_author).exclude(pk=self.entry.pk).get()
        self.assertTrue(created.serial)
        self.assertEqual(
            created.fqid,
            f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/{created.serial}",
        )

    def test_web_edit_keeps_entry_serial_and_fqid_stable(self):
        """Verify editing an entry in web UI does not change its canonical serial/fqid identity."""
        self.client.force_login(self.owner_user)
        original_serial = self.entry.serial
        original_fqid = self.entry.fqid

        response = self.client.post(
            reverse(
                "public-author-post-edit-page",
                kwargs={"author_id": self.owner_author.id, "serial": self.entry.serial},
            ),
            {
                "title": "Updated title",
                "content": "Updated content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.serial, original_serial)
        self.assertEqual(self.entry.fqid, original_fqid)

    def test_api_update_keeps_entry_serial_and_fqid_stable(self):
        """API RAHHHHH: Verify API update/PUT changes content fields but preserves entry identity URL values."""
        self.client.force_login(self.owner_user)
        original_serial = self.entry.serial
        original_fqid = self.entry.fqid

        response = self.client.put(
            f"/api/authors/{self.owner_author.id}/posts/{self.entry.serial}/",
            {
                "title": "API Updated",
                "content": "API Updated content",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.serial, original_serial)
        self.assertEqual(self.entry.fqid, original_fqid)

    def test_same_serial_allowed_for_different_authors(self):
        """Verify serial uniqueness is scoped per author so URLs remain predictable per identity."""
        other_entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.other_author.id}/posts/{self.entry.serial}",
            serial=self.entry.serial,
            author=self.other_author,
            title="Other author post",
            content="Different author, same serial",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        self.assertNotEqual(other_entry.author_id, self.entry.author_id)
        self.assertEqual(other_entry.serial, self.entry.serial)
        self.assertNotEqual(other_entry.fqid, self.entry.fqid)
