from django.contrib.auth.models import User
from django.test import override_settings
from typing import Any
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from social.models import Author, Comment, CommentLike, Entry, EntryContentType, EntryVisibility
from social.serializers.comment_like import CommentLikeSerializer


@override_settings(BASE_URL="")
class FullUrlIdentityApiTests(APITestCase):
    """US.64 Ensure API object identifiers are always full URLs, even without BASE_URL."""

    def setUp(self):
        self.api_client = APIClient()

        self.owner_user = User.objects.create_user(username="owner", password="pass123")
        self.owner_author = Author.objects.get(user=self.owner_user)

        self.actor_user = User.objects.create_user(username="actor", password="pass123")
        self.actor_author = Author.objects.get(user=self.actor_user)

    def test_api_creates_full_url_ids_without_base_url(self):
        self.api_client.force_authenticate(user=self.owner_user)
        create_entry_url = f"/api/authors/{self.owner_author.id}/posts/"

        create_entry_response: Any = self.api_client.post(
            create_entry_url,
            {
                "title": "Post title",
                "content": "Post content",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            format="json",
        )

        self.assertEqual(create_entry_response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            create_entry_response.data["id"].startswith(
                f"http://testserver/api/authors/{self.owner_author.id}/posts/"
            )
        )

        serial = create_entry_response.data["id"].rstrip("/").split("/")[-1]
        entry = Entry.objects.get(author=self.owner_author, serial=serial)

        self.api_client.force_authenticate(user=self.actor_user)
        create_like_url = f"/api/authors/{self.owner_author.id}/posts/{entry.serial}/likes/"
        create_like_response: Any = self.api_client.post(create_like_url, format="json")

        self.assertEqual(create_like_response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            create_like_response.data["id"].startswith(
                f"http://testserver/api/authors/{self.actor_author.id}/liked/"
            )
        )

        create_comment_url = f"/api/authors/{self.owner_author.id}/posts/{entry.serial}/comments/"
        create_comment_response: Any = self.api_client.post(
            create_comment_url,
            {
                "content": "Nice post",
                "contentType": "text/plain",
            },
            format="json",
        )

        self.assertEqual(create_comment_response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            create_comment_response.data["id"].startswith(
                f"http://testserver/api/authors/{self.actor_author.id}/commented/"
            )
        )

    def test_comment_like_serializer_uses_full_url_id_field(self):
        entry = Entry.objects.create(
            fqid=f"http://testserver/api/authors/{self.owner_author.id}/posts/local-entry",
            serial="local-entry",
            author=self.owner_author,
            title="Entry",
            content="Entry content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        comment = Comment.objects.create(
            fqid=f"http://testserver/api/authors/{self.actor_author.id}/commented/example-comment-id",
            author=self.actor_author,
            entry=entry,
            content="Comment",
            content_type=EntryContentType.PLAIN,
        )

        like = CommentLike.objects.create(
            fqid=f"http://testserver/api/authors/{self.actor_author.id}/liked/example-like-id",
            comment=comment,
            author=self.actor_author,
        )

        serialized = dict(CommentLikeSerializer(like).data)
        self.assertEqual(serialized["id"], like.fqid)
        self.assertNotIn("fqid", serialized)
