from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author, Entry, EntryContentType, EntryVisibility


class AuthorEntryCreationTests(TestCase):
    """US/9 and US/14"""

    def setUp(self):
        """Create owner/non-owner local authors and a reusable create URL for tests."""
        self.owner_user = User.objects.create_user(username="owner", password="pass123")
        self.owner_author = Author.objects.get(user=self.owner_user)
        self.owner_author.display_name = "Owner"
        self.owner_author.is_local = True
        self.owner_author.save()

        self.viewer_user = User.objects.create_user(username="viewer", password="pass123")
        self.viewer_author = Author.objects.get(user=self.viewer_user)
        self.viewer_author.display_name = "Viewer"
        self.viewer_author.is_local = True
        self.viewer_author.save()

        self.other_user = User.objects.create_user(username="other", password="pass123")
        self.other_author = Author.objects.get(user=self.other_user)
        self.other_author.display_name = "Other"
        self.other_author.is_local = True
        self.other_author.save()

    def _create_url(self, author_id=None):
        """Return post creation URL for the given author or default owner."""
        return reverse(
            "public-author-post-create-page",
            kwargs={"author_id": author_id or self.owner_author.id},
        )

    def test_unauthenticated_user_redirected_from_create_page_get(self):
        """Verify unauthenticated users are redirected to login for create page GET."""
        response = self.client.get(self._create_url())

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_unauthenticated_user_redirected_from_create_page_post(self):
        """Verify unauthenticated users are redirected to login for create page POST."""
        response = self.client.post(
            self._create_url(),
            {
                "title": "Should not save",
                "content": "Should not save",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
        self.assertEqual(Entry.objects.count(), 0)

    def test_owner_can_view_create_page(self):
        """Verify owner can open the create entry page."""
        self.client.force_login(self.owner_user)
        response = self.client.get(self._create_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Create a New Post")

    def test_non_owner_cannot_view_other_authors_create_page(self):
        """Verify non-owner cannot access another author's create page."""
        self.client.force_login(self.other_user)
        response = self.client.get(self._create_url(author_id=self.owner_author.id))

        self.assertEqual(response.status_code, 403)

    def test_non_owner_cannot_submit_create_for_other_author(self):
        """Verify non-owner cannot submit a create request for another author."""
        self.client.force_login(self.other_user)
        response = self.client.post(
            self._create_url(author_id=self.owner_author.id),
            {
                "title": "Hacked create",
                "content": "Should not be created",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Entry.objects.count(), 0)

    def test_owner_can_create_plain_text_thought_entry(self):
        """Verify owner can create a plain text entry for sharing thoughts."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._create_url(),
            {
                "title": "My thoughts",
                "content": "Today I learned something cool.",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        entry = Entry.objects.get(author=self.owner_author)
        self.assertEqual(entry.title, "My thoughts")
        self.assertEqual(entry.content, "Today I learned something cool.")
        self.assertEqual(entry.content_type, EntryContentType.PLAIN)
        self.assertEqual(entry.visibility, EntryVisibility.PUBLIC)

    def test_owner_can_create_markdown_entry(self):
        """Verify owner can create markdown entry content for formatted thoughts."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._create_url(),
            {
                "title": "Markdown post",
                "content": "# Heading\n\nSome **bold** text.",
                "content_type": EntryContentType.MARKDOWN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        entry = Entry.objects.get(author=self.owner_author)
        self.assertEqual(entry.content_type, EntryContentType.MARKDOWN)

    def test_owner_can_create_picture_style_entry_with_image_content_type(self):
        """Verify owner can create image-typed entry for picture sharing scenarios."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._create_url(),
            {
                "title": "Photo update",
                "content": "https://images.example.com/picture.png",
                "content_type": EntryContentType.IMAGE_PNG,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        entry = Entry.objects.get(author=self.owner_author)
        self.assertEqual(entry.title, "Photo update")
        self.assertEqual(entry.content_type, EntryContentType.IMAGE_PNG)

    def test_create_entry_generates_serial_and_predictable_fqid(self):
        """Verify creation generates serial and stable fqid URL shape tied to author id."""
        self.client.force_login(self.owner_user)
        self.client.post(
            self._create_url(),
            {
                "title": "Identity test",
                "content": "Identity content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        entry = Entry.objects.get(author=self.owner_author)
        self.assertTrue(entry.serial)
        self.assertEqual(
            entry.fqid,
            f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/{entry.serial}",
        )

    def test_create_entry_redirects_to_owner_profile(self):
        """Verify successful create redirects back to owner's profile page."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._create_url(),
            {
                "title": "Redirect post",
                "content": "Redirect content",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertRedirects(
            response,
            reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}),
        )

    def test_invalid_visibility_choice_does_not_create_entry(self):
        """Verify invalid visibility choice re-renders form and does not create entry."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._create_url(),
            {
                "title": "Bad visibility",
                "content": "Should fail",
                "content_type": EntryContentType.PLAIN,
                "visibility": "BAD_CHOICE",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Entry.objects.count(), 0)

    def test_invalid_content_type_does_not_create_entry(self):
        """Verify invalid content type re-renders form and does not create entry."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._create_url(),
            {
                "title": "Bad type",
                "content": "Should fail",
                "content_type": "application/json",
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Entry.objects.count(), 0)

    def test_owner_can_create_blank_title_and_content_by_current_rules(self):
        """Verify blank title/content are currently accepted by model/form settings."""
        self.client.force_login(self.owner_user)
        response = self.client.post(
            self._create_url(),
            {
                "title": "",
                "content": "",
                "content_type": EntryContentType.PLAIN,
                "visibility": EntryVisibility.PUBLIC,
            },
        )

        self.assertEqual(response.status_code, 302)
        entry = Entry.objects.get(author=self.owner_author)
        self.assertEqual(entry.title, "")
        self.assertEqual(entry.content, "")

    def test_local_viewer_can_see_owners_public_created_entry(self):
        """Verify other local authors can view owner's PUBLIC entries after creation."""
        Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/public-1",
            serial="public-1",
            author=self.owner_author,
            title="Visible post",
            content="Visible content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        self.client.force_login(self.viewer_user)
        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Visible post")
        self.assertContains(response, "Visible content")

    def test_local_viewer_cannot_see_owners_friends_only_entry_without_friendship(self):
        """Verify local non-friend cannot see friends-only entries after owner creates them."""
        Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.owner_author.id}/posts/friends-1",
            serial="friends-1",
            author=self.owner_author,
            title="Friends only",
            content="Secret",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
        )

        self.client.force_login(self.viewer_user)
        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Friends only")

    def test_create_page_for_unknown_author_returns_404(self):
        """Verify create route returns 404 for unknown author ids."""
        self.client.force_login(self.owner_user)
        response = self.client.get(self._create_url(author_id="00000000-0000-0000-0000-000000000000"))

        self.assertEqual(response.status_code, 404)
