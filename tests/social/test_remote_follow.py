from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author, Entry, FollowRequest, Node


class RemoteFollowTests(TestCase):
    def setUp(self):
        self.password = "password123"

        self.local_user = User.objects.create_user(
            username="localuser",
            password=self.password,
        )
        self.local_author = Author.objects.get(user=self.local_user)
        self.local_author.display_name = "Local User"
        self.local_author.host = "http://127.0.0.1:8000/"
        self.local_author.is_local = True
        self.local_author.fqid = f"http://127.0.0.1:8000/api/authors/{self.local_author.id}"
        self.local_author.save()

        self.other_user = User.objects.create_user(
            username="otherlocal",
            password=self.password,
        )
        self.other_author = Author.objects.get(user=self.other_user)
        self.other_author.display_name = "WillTesting"
        self.other_author.host = "http://127.0.0.1:8000/"
        self.other_author.is_local = True
        self.other_author.fqid = f"http://127.0.0.1:8000/api/authors/{self.other_author.id}"
        self.other_author.save()

        self.search_url = reverse("author-search-page")
        self.inbox_url = reverse("inbox", kwargs={"author_id": self.local_author.id})

        self.client.force_login(self.local_user)

    def test_author_search_page_only_returns_local_authors(self):
        remote_author = Author.objects.create(
            display_name="WillTesting Remote",
            host="http://remote.test/",
            fqid="http://remote.test/api/authors/999",
            is_local=False,
        )

        response = self.client.get(self.search_url, {"q": "willtesting"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "WillTesting")
        self.assertNotContains(response, remote_author.display_name)

    @patch("social.views.send_follow_to_remote_author", return_value=True)
    def test_remote_follow_from_ui_success(self, mock_send):
        response = self.client.post(
            self.search_url,
            {
                "remote_author_id": "http://remote.test/api/authors/123",
                "remote_author_display_name": "Remote User",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            Author.objects.filter(
                fqid="http://remote.test/api/authors/123",
                is_local=False,
                display_name="Remote User",
            ).exists()
        )

        remote_author = Author.objects.get(fqid="http://remote.test/api/authors/123")
        follow_request = FollowRequest.objects.filter(
            actor=self.local_author,
            object=remote_author,
            status=FollowRequest.Status.PENDING,
        ).first()

        self.assertIsNotNone(follow_request)
        self.assertContains(response, "Follow request sent to Remote User")
        mock_send.assert_called_once_with(self.local_author, remote_author)

    @patch("social.views.send_unfollow_to_remote_author", return_value=True)
    def test_remote_unfollow_from_profile_notifies_remote_node(self, mock_unfollow):
        remote_author = Author.objects.create(
            display_name="Remote User",
            host="http://remote.test/",
            fqid="http://remote.test/api/authors/123",
            is_local=False,
        )
        FollowRequest.objects.create(
            fqid=f"http://127.0.0.1:8000/api/authors/{remote_author.id}/followers/{self.local_author.id}",
            actor=self.local_author,
            object=remote_author,
            msg_summary="accepted",
            status=FollowRequest.Status.ACCEPTED,
        )

        response = self.client.post(
            reverse("unfollow-author", kwargs={"author_id": remote_author.id}),
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            FollowRequest.objects.filter(actor=self.local_author, object=remote_author).exists()
        )
        mock_unfollow.assert_called_once_with(self.local_author, remote_author)

    @patch("social.views.send_unfollow_to_remote_author", return_value=True)
    def test_remote_unfollow_from_api_notifies_remote_node(self, mock_unfollow):
        remote_author = Author.objects.create(
            display_name="Remote User",
            host="http://remote.test/",
            fqid="http://remote.test/api/authors/1234",
            is_local=False,
        )
        FollowRequest.objects.create(
            fqid=f"http://127.0.0.1:8000/api/authors/{remote_author.id}/followers/{self.local_author.id}",
            actor=self.local_author,
            object=remote_author,
            msg_summary="accepted",
            status=FollowRequest.Status.ACCEPTED,
        )

        response = self.client.delete(
            reverse(
                "following-detail",
                kwargs={"author_id": self.local_author.id, "following_fqid": remote_author.fqid},
            )
        )

        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            FollowRequest.objects.filter(actor=self.local_author, object=remote_author).exists()
        )
        mock_unfollow.assert_called_once_with(self.local_author, remote_author)

    @patch("social.views.send_follow_to_remote_author", return_value=False)
    def test_remote_follow_from_ui_failure_deletes_follow_request(self, mock_send):
        response = self.client.post(
            self.search_url,
            {
                "remote_author_id": "http://remote.test/api/authors/456",
                "remote_author_display_name": "Broken Remote",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)

        remote_author = Author.objects.get(fqid="http://remote.test/api/authors/456")
        self.assertTrue(remote_author.is_local is False)
        self.assertFalse(
            FollowRequest.objects.filter(
                actor=self.local_author,
                object=remote_author,
            ).exists()
        )
        self.assertContains(response, "Failed to send follow request to remote node.")
        mock_send.assert_called_once()

    @patch("social.views.send_follow_to_remote_author", return_value=True)
    def test_remote_follow_duplicate_request_is_blocked(self, mock_send):
        remote_author = Author.objects.create(
            display_name="Remote User",
            host="http://remote.test/",
            fqid="http://remote.test/api/authors/789",
            is_local=False,
        )

        FollowRequest.objects.create(
            fqid=f"http://127.0.0.1:8000/api/authors/{remote_author.id}/followers/{self.local_author.id}",
            actor=self.local_author,
            object=remote_author,
            msg_summary="already exists",
            status=FollowRequest.Status.PENDING,
        )

        response = self.client.post(
            self.search_url,
            {
                "remote_author_id": remote_author.fqid,
                "remote_author_display_name": remote_author.display_name,
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Follow request already exists.")
        mock_send.assert_not_called()

    def test_inbox_rejects_unknown_node_follow(self):
        payload = {
            "type": "Follow",
            "id": "http://unknown.test/api/authors/abc/follow/local",
            "actor": "http://unknown.test/api/authors/abc",
            "object": self.local_author.fqid,
        }

        response = self.client.post(
            self.inbox_url,
            data=payload,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "Unknown or unapproved node.")
        self.assertEqual(FollowRequest.objects.count(), 0)

    def test_inbox_accepts_known_node_follow_and_creates_follow_request(self):
        Node.objects.create(
            host="http://remote.test",
            api_base="http://remote.test/api/",
            display_name="Remote Node",
            is_active=True,
            is_approved=True,
            outbound_username="outbound_user",
            outbound_password="outbound_pass",
        )

        payload = {
            "type": "Follow",
            "id": "http://remote.test/api/authors/abc/follow/local",
            "actor": "http://remote.test/api/authors/abc",
            "object": self.local_author.fqid,
        }

        response = self.client.post(
            self.inbox_url,
            data=payload,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["detail"], "Follow request received.")

        remote_author = Author.objects.get(fqid="http://remote.test/api/authors/abc")
        follow_request = FollowRequest.objects.filter(
            actor=remote_author,
            object=self.local_author,
            status=FollowRequest.Status.PENDING,
        ).first()

        self.assertIsNotNone(follow_request)
        self.assertFalse(remote_author.is_local)

    def test_inbox_accepts_known_node_post_and_creates_entry(self):
        Node.objects.create(
            host="http://remote.test",
            api_base="http://remote.test/api/",
            display_name="Remote Node",
            is_active=True,
            is_approved=True,
            outbound_username="outbound_user",
            outbound_password="outbound_pass",
        )

        remote_author = Author.objects.create(
            display_name="Remote Poster",
            host="http://remote.test/",
            fqid="http://remote.test/api/authors/poster",
            is_local=False,
        )

        payload = {
            "type": "Post",
            "id": "http://remote.test/api/authors/poster/posts/post-1",
            "actor": remote_author.fqid,
            "title": "Remote Test Post",
            "content": "Hello from remote",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        }

        response = self.client.post(
            self.inbox_url,
            data=payload,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["detail"], "Post received.")

        entry = Entry.objects.get(fqid=payload["id"])
        self.assertEqual(entry.author, remote_author)
        self.assertEqual(entry.title, "Remote Test Post")
        self.assertEqual(entry.content, "Hello from remote")

    def test_inbox_duplicate_remote_post_returns_200(self):
        Node.objects.create(
            host="http://remote.test",
            api_base="http://remote.test/api/",
            display_name="Remote Node",
            is_active=True,
            is_approved=True,
            outbound_username="outbound_user",
            outbound_password="outbound_pass",
        )

        remote_author = Author.objects.create(
            display_name="Remote Poster",
            host="http://remote.test/",
            fqid="http://remote.test/api/authors/poster2",
            is_local=False,
        )

        entry_fqid = "http://remote.test/api/authors/poster2/posts/post-2"

        Entry.objects.create(
            fqid=entry_fqid,
            serial="post-2",
            author=remote_author,
            title="Existing",
            content="Already here",
            content_type="text/plain",
            visibility="PUBLIC",
        )

        payload = {
            "type": "Post",
            "id": entry_fqid,
            "actor": remote_author.fqid,
            "title": "Existing",
            "content": "Already here",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        }

        response = self.client.post(
            self.inbox_url,
            data=payload,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["detail"], "Post already exists.")
        self.assertEqual(Entry.objects.filter(fqid=entry_fqid).count(), 1)
