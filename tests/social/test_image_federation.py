import base64
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIRequestFactory

from social.federation import deliver_entry_to_remote_followers
from social.models import Author, Entry, EntryVisibility, FollowRequest, Node
from social.views import InboxView


class ImageFederationTests(TestCase):
    NODE_USER = "node_user"
    NODE_PASS = "node_pass"

    def setUp(self):
        self.factory = APIRequestFactory()

        self.local_user = User.objects.create_user(username="local", password="pass123")
        self.local_author = Author.objects.get(user=self.local_user)
        self.local_author.display_name = "Local"
        self.local_author.host = "http://localhost:8000/api/"
        self.local_author.fqid = f"http://localhost:8000/api/authors/{self.local_author.id}"
        self.local_author.save()

        self.remote_author = Author.objects.create(
            display_name="Remote",
            is_local=False,
            host="http://remote.test/",
            fqid="http://remote.test/api/authors/remote-1",
        )

        Node.objects.create(
            host="http://remote.test/",
            api_base="http://remote.test/api/",
            display_name="Remote Node",
            is_active=True,
            is_approved=True,
            outbound_username=self.NODE_USER,
            outbound_password=self.NODE_PASS,
            inbound_username=self.NODE_USER,
            inbound_password=self.NODE_PASS,
        )

        FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.local_author.id}/followers/remote-1",
            actor=self.remote_author,
            object=self.local_author,
            status=FollowRequest.Status.ACCEPTED,
            msg_summary="Remote follows Local",
        )

        self.entry = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.local_author.id}/posts/image-post",
            serial="image-post",
            author=self.local_author,
            title="Image Post",
            content="Look at this",
            content_type="text/plain",
            image="http://localhost:8000/media/uploads/images/example.png",
            visibility=EntryVisibility.PUBLIC,
        )

    def _basic_auth_header(self):
        credentials = base64.b64encode(f"{self.NODE_USER}:{self.NODE_PASS}".encode()).decode()
        return f"Basic {credentials}"

    @patch("social.federation.make_authenticated_request")
    def test_deliver_entry_to_remote_followers_includes_image(self, mock_request):
        mock_request.return_value.status_code = 201

        deliver_entry_to_remote_followers(self.entry)

        self.assertTrue(mock_request.called)
        kwargs = mock_request.call_args.kwargs
        self.assertIn("json", kwargs)
        payload = kwargs["json"]
        self.assertEqual(payload["type"], "entry")
        self.assertEqual(payload["image"], self.entry.image)

    def test_inbox_post_persists_image_url(self):
        inbox_url = reverse("inbox", kwargs={"author_id": self.local_author.id})
        inbox_view = InboxView.as_view()

        payload = {
            "type": "entry",
            "id": "http://remote.test/api/authors/remote-1/posts/post-with-image",
            "actor": self.remote_author.fqid,
            "title": "Remote image post",
            "content": "Image attached",
            "contentType": "text/plain",
            "image": "http://remote.test/media/uploads/images/remote-image.png",
            "visibility": "PUBLIC",
        }

        request = self.factory.post(
            inbox_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=self._basic_auth_header(),
        )
        response = inbox_view(request, author_id=self.local_author.id)
        self.assertEqual(response.status_code, 201)

        created = Entry.objects.get(fqid=payload["id"])
        self.assertEqual(created.image, payload["image"])

    def test_inbox_post_uses_content_as_image_fallback(self):
        inbox_url = reverse("inbox", kwargs={"author_id": self.local_author.id})
        inbox_view = InboxView.as_view()

        payload = {
            "type": "Post",
            "id": "http://remote.test/api/authors/remote-1/posts/post-image-fallback",
            "actor": self.remote_author.fqid,
            "title": "Remote fallback image",
            "content": "http://remote.test/media/uploads/images/fallback.png",
            "contentType": "image/png",
            "visibility": "PUBLIC",
        }

        request = self.factory.post(
            inbox_url,
            payload,
            format="json",
            HTTP_AUTHORIZATION=self._basic_auth_header(),
        )
        response = inbox_view(request, author_id=self.local_author.id)
        self.assertEqual(response.status_code, 201)

        created = Entry.objects.get(fqid=payload["id"])
        self.assertEqual(created.image, payload["content"])
