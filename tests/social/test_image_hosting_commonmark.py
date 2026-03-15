import io
import shutil
import tempfile
from PIL import Image
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.test import override_settings
from rest_framework.test import APITestCase

from social.models import Author, EntryVisibility, EntryContentType

TEMP_MEDIA_ROOT = tempfile.mkdtemp()

@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class ImageHostingCommonMarkTests(APITestCase):
    """
    Tests for User Story: "As a node admin, images can be hosted on my node,
    so that my users can use them in their CommonMark entries."
    """

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        """Create a local user + Author."""
        self.user = User.objects.create_user(username="author_user", password="password123")
        self.author = Author.objects.get(user=self.user)
        self.author.display_name = "Image Uploader"
        self.author.is_local = True
        self.author.save()

    def _generate_dummy_image(self):
        """Helper to create a valid small PNG image in memory."""
        file_obj = io.BytesIO()
        image = Image.new("RGB", size=(50, 50), color=(255, 0, 0))
        image.save(file_obj, "PNG")
        file_obj.seek(0)
        return SimpleUploadedFile("test_image.png", file_obj.read(), content_type="image/png")

    def test_hosted_image_url_can_be_used_in_commonmark_entry(self):
        self.client.force_login(self.user)

        # 1) Upload/host an image on THIS node
        upload_url = reverse("image-upload")
        dummy_image = self._generate_dummy_image()
        
        upload_resp = self.client.post(upload_url, {"image": dummy_image}, format="multipart")
        self.assertEqual(upload_resp.status_code, 201)
        
        hosted_url = upload_resp.json().get("url")
        
        # REQUIRED ASSERTS for "hosted on my node":
        self.assertTrue(hosted_url, "Upload response should include the hosted image URL.")
        # Make sure the hosted URL resembles a media URL served by this node
        self.assertIn("/media/", hosted_url, "The hosted URL should point to our media directory.")

        # 2) Create a CommonMark entry referencing the hosted image URL
        entry_create_url = reverse("entry-list", kwargs={"author_id": self.author.id})
        post_data = {
            "title": "My Markdown Image Post",
            "content": f"Normal text.\n\n![my hosted image]({hosted_url})",
            "contentType": "text/markdown",  # Valid in this repo's EntryContentType (or string match)
            "visibility": EntryVisibility.PUBLIC
        }
        create_resp = self.client.post(entry_create_url, post_data, format="json")
        self.assertEqual(create_resp.status_code, 201, f"Failed to create entry: {create_resp.content}")
        
        response_json = create_resp.json()
        self.assertTrue(response_json.get("serial") or response_json.get("id"), "Response missing ID or serial.")
        post_serial = response_json.get("serial") or response_json.get("id").split('/')[-1]

        # 3) Fetch the entry via entry detail endpoint (which renders HTML using django-markdownify)
        # Using the standard UI route as the API explicitly leaves 'content' as raw markdown
        entry_detail_html_url = reverse("entry-detail-page", kwargs={
            "author_id": self.author.id, "serial": post_serial
        })
        
        html_resp = self.client.get(entry_detail_html_url)
        self.assertEqual(html_resp.status_code, 200)
        
        rendered_html = html_resp.content.decode("utf-8")
        
        # REQUIRED ASSERTS for "usable in CommonMark entries":
        self.assertIn("<img", rendered_html, "The markdown-rendered output should contain an image tag.")
        self.assertIn(hosted_url, rendered_html, "The rendered image tag should contain the hosted URL.")
        self.assertIn('alt="my hosted image"', rendered_html, "The markdown parser should preserve the alt text.")

    def test_commonmark_preserves_img_but_strips_script(self):
        """Verify django-markdownify strips malicious injected script tags."""
        self.client.force_login(self.user)

        # 1) Upload and host an image
        upload_url = reverse("image-upload")
        dummy_image = self._generate_dummy_image()
        upload_resp = self.client.post(upload_url, {"image": dummy_image}, format="multipart")
        self.assertEqual(upload_resp.status_code, 201, "Failed to upload image during XSS test")
        hosted_url = upload_resp.json().get("url")

        # 2) Create a malicious entry containing both Good Markdown Img & Bad XSS Script
        malicious_markdown = f"Here is my picture ![test]({hosted_url}) \n\n <script>alert('XSS Attack');</script>"
        
        entry_create_url = reverse("entry-list", kwargs={"author_id": self.author.id})
        post_data = {
            "title": "Testing XSS Injection",
            "content": malicious_markdown,
            "contentType": "text/markdown",
            "visibility": EntryVisibility.PUBLIC
        }
        create_resp = self.client.post(entry_create_url, post_data, format="json")
        self.assertEqual(create_resp.status_code, 201, f"Failed to create entry: {create_resp.content}")
        
        response_json = create_resp.json()
        self.assertTrue(response_json.get("serial") or response_json.get("id"), "Response missing ID or serial.")
        post_serial = response_json.get("serial") or response_json.get("id").split('/')[-1]

        # 3) Fetch the rendered HTML
        entry_detail_html_url = reverse("entry-detail-page", kwargs={
            "author_id": self.author.id, "serial": post_serial
        })
        html_resp = self.client.get(entry_detail_html_url)
        self.assertEqual(html_resp.status_code, 200, "Failed to fetch rendered HTML page")
        rendered_html = html_resp.content.decode("utf-8")

        # Ensure image is safely preserved
        self.assertIn("<img", rendered_html)
        self.assertIn(hosted_url, rendered_html)

        # Ensure script tag is stripped by django-markdownify (Bleach strips tags, but leaves inner text)
        self.assertNotIn("<script>alert('XSS Attack');</script>", rendered_html)

