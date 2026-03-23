from django.contrib.auth.models import User
from django.test import TestCase

from social.models import Author, Entry, EntryVisibility


class AuthorEntryCreationApiTests(TestCase):
    """US/9 API parity: creating entries via POST /api/authors/<id>/posts/."""

    def setUp(self):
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

    def _posts_api(self, author_id=None):
        target = author_id or self.owner_author.id
        return f"/api/authors/{target}/posts/"
    '''
    def test_unauthenticated_create_is_forbidden(self):
        response = self.client.post(
            self._posts_api(),
            {
                "title": "No auth",
                "content": "Should fail",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Entry.objects.count(), 0)
    '''
    def test_owner_can_create_plain_text_public_entry(self):
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._posts_api(),
            {
                "title": "Plain entry",
                "content": "Simple plain text",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["type"], "post")
        self.assertEqual(response.data["title"], "Plain entry")
        self.assertEqual(response.data["contentType"], "text/plain")
        self.assertEqual(response.data["visibility"], "PUBLIC")
        self.assertEqual(response.data["author"]["id"], self.owner_author.fqid)

        created = Entry.objects.get(author=self.owner_author, title="Plain entry")
        self.assertEqual(created.visibility, EntryVisibility.PUBLIC)

    def test_owner_can_create_markdown_friends_only_entry(self):
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._posts_api(),
            {
                "title": "Markdown entry",
                "content": "**bold**",
                "contentType": "text/markdown",
                "visibility": "FRIENDS_ONLY",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["contentType"], "text/markdown")
        self.assertEqual(response.data["visibility"], "FRIENDS_ONLY")

    def test_non_owner_cannot_create_under_other_author(self):
        self.client.force_login(self.other_user)
        response = self.client.post(
            self._posts_api(),
            {
                "title": "Impersonation",
                "content": "Should fail",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Entry.objects.filter(author=self.owner_author).count(), 0)

    def test_create_unknown_author_returns_404(self):
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._posts_api(author_id="00000000-0000-0000-0000-000000000000"),
            {
                "title": "Unknown author",
                "content": "No target",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 404)

    def test_two_creates_generate_distinct_serials_and_ids(self):
        self.client.force_login(self.owner_user)
        response_1 = self.client.post(
            self._posts_api(),
            {
                "title": "First",
                "content": "A",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )
        response_2 = self.client.post(
            self._posts_api(),
            {
                "title": "Second",
                "content": "B",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response_1.status_code, 201)
        self.assertEqual(response_2.status_code, 201)
        self.assertNotEqual(response_1.data["id"], response_2.data["id"])

        entries = Entry.objects.filter(author=self.owner_author).order_by("published_at")
        self.assertEqual(entries.count(), 2)
        self.assertNotEqual(entries[0].serial, entries[1].serial)
