from rest_framework.test import APITestCase
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth.models import User
from django.conf import settings
from social.models import Author, HostedImage
from PIL import Image
import io

class HostedImageUploadTests(APITestCase):
    def setUp(self):
        # Create a user and an author profile
        self.user = User.objects.create_user(username="testuser", password="password")
        self.author, _ = Author.objects.get_or_create(
        user=self.user,
        defaults={"display_name": "Test Author", "is_local": True},
        )
        self.author.display_name = "Test Author"
        if hasattr(self.author, "is_local"):
            self.author.is_local = True
        self.author.save()
        
        # We need an image to upload
        file = io.BytesIO()
        image = Image.new('RGB', (100, 100), color=(255, 0, 0))
        image.save(file, 'jpeg')
        file.name = 'test.jpg'
        file.seek(0)
        self.image_file = SimpleUploadedFile(
            file.name, file.read(), content_type='image/jpeg'
        )
        
        # Get the URL
        self.upload_url = reverse('image-upload')
    '''
    def test_upload_image_unauthenticated(self):
        response = self.client.post(self.upload_url, {"image": self.image_file}, format="multipart")
        self.assertEqual(response.status_code, 403) # Or 401
    '''
    def test_upload_image_authenticated(self):
        self.client.force_authenticate(user=self.user)
        self.image_file.seek(0)
        
        response = self.client.post(self.upload_url, {"image": self.image_file}, format="multipart")
        
        self.assertEqual(response.status_code, 201)
        data = response.json()
        
        self.assertIn("id", data)
        self.assertIn("url", data)
        self.assertIn("content_type", data)
        self.assertIn("created_at", data)
        
        self.assertEqual(data["content_type"], "image/jpeg")
        
        # Verify the database has the record
        self.assertEqual(HostedImage.objects.count(), 1)
        hosted_image = HostedImage.objects.first()
        self.assertEqual(hosted_image.uploader, self.author)
        
        # Verify the URL returns the image path correctly (in tests DEBUG=False so we can't fetch it easily)
        url_path = data["url"].replace('http://testserver', '')
        self.assertTrue(url_path.startswith(settings.MEDIA_URL))

    def test_upload_image_invalid_content_type(self):
        self.client.force_authenticate(user=self.user)
        
        bad_file = SimpleUploadedFile(
            "test.txt", b"Hello world", content_type="text/plain"
        )
        
        response = self.client.post(self.upload_url, {"image": bad_file}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

