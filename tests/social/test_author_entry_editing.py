from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author, Entry, EntryContentType, EntryVisibility


class AuthorEntryEditingWorkflowTests(TestCase):
    def setUp(self):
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

    def test_unauthenticated_user_redirected_from_edit_page(self):
        response = self.client.get(
            reverse(
                "public-author-post-edit-page",
                kwargs={"author_id": self.owner_author.id, "serial": self.entry.serial},
            )
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_owner_can_view_edit_page(self):
        self.client.force_login(self.owner_user)

        response = self.client.get(
            reverse(
                "public-author-post-edit-page",
                kwargs={"author_id": self.owner_author.id, "serial": self.entry.serial},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit Post")

    def test_non_owner_cannot_view_edit_page(self):
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse(
                "public-author-post-edit-page",
                kwargs={"author_id": self.owner_author.id, "serial": self.entry.serial},
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_non_owner_cannot_submit_edit(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse(
                "public-author-post-edit-page",
                kwargs={"author_id": self.owner_author.id, "serial": self.entry.serial},
            ),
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
        self.client.force_login(self.owner_user)
        original_pk = self.entry.pk

        response = self.client.post(
            reverse(
                "public-author-post-edit-page",
                kwargs={"author_id": self.owner_author.id, "serial": self.entry.serial},
            ),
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
