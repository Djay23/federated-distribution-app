from django.test import TestCase
from django.contrib.auth.models import User
from social.models import Author, Entry, EntryContentType, EntryVisibility
from django.urls import reverse


class XSSPreventionTests(TestCase):
    """US/63: As a node admin, I want my node's UI to only communicate with my node's web server, so I can prevent XSS"""

    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="pass123")
        self.author = Author.objects.get(user=self.user)
        self.author.is_local = True
        self.author.host = "http://localhost:8000/api/"
        self.author.save()

    def test_xss_script_tag_is_escaped_in_post_title(self):
        """Verify script tags in post titles are escaped and not executed"""
        self.client.force_login(self.user)
        entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.author.id}/posts/xss-test",
            serial="xss-test",
            author=self.author,
            title="<script>alert('xss')</script>",
            content="test content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.author.id}))

        self.assertNotContains(response, "<script>alert('xss')</script>")
        self.assertContains(response, "&lt;script&gt;")

    def test_xss_script_tag_is_escaped_in_post_content(self):
        """Verify script tags in post content are escaped and not executed"""
        self.client.force_login(self.user)
        entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.author.id}/posts/xss-content",
            serial="xss-content",
            author=self.author,
            title="Normal title",
            content="<script>alert('xss')</script>",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.author.id}))

        self.assertNotContains(response, "<script>alert('xss')</script>")
    '''
    def test_csp_header_is_present(self):
        """Verify Content Security Policy header is present in responses"""
        response = self.client.get(reverse("login_page"))
        self.assertIn("Content-Security-Policy", response.headers)
    '''
    def test_x_frame_options_header_is_present(self):
        """Verify X-Frame-Options header is set to prevent clickjacking"""
        response = self.client.get(reverse("login_page"))
        self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")

    def test_content_type_nosniff_header_is_present(self):
        """Verify X-Content-Type-Options header is set"""
        response = self.client.get(reverse("login_page"))
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")

    def test_xss_in_display_name_is_escaped(self):
        """Verify script tags in author display names are escaped"""
        self.author.display_name = "<script>alert('xss')</script>"
        self.author.save()

        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.author.id}))

        self.assertNotContains(response, "<script>alert('xss')</script>")
        self.assertContains(response, "&lt;script&gt;")
