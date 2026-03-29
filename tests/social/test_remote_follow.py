import base64
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author, Entry, FollowRequest, Node


class RemoteFollowTests(TestCase):
    # Credentials used by the remote.test node for inbound authentication
    INBOX_NODE_USER = "remote_in"
    INBOX_NODE_PASS = "remote_pass"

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

    def _basic_auth_header(self, username, password):
        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
        return f"Basic {credentials}"

    def _inbox_auth(self):
        """Returns Basic Auth header for the remote.test node."""
        return self._basic_auth_header(self.INBOX_NODE_USER, self.INBOX_NODE_PASS)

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
        # The view immediately sets ACCEPTED (optimistic — the remote spec says treat as followed)
        follow_request = FollowRequest.objects.filter(
            actor=self.local_author,
            object=remote_author,
            status=FollowRequest.Status.ACCEPTED,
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
    def test_remote_follow_from_ui_failure_keeps_follow_request(self, mock_send):
        """When the send fails, the FollowRequest is kept (ACCEPTED) with a warning message."""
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
        self.assertFalse(remote_author.is_local)
        # The follow request is kept with ACCEPTED status even when send fails
        self.assertTrue(
            FollowRequest.objects.filter(
                actor=self.local_author,
                object=remote_author,
                status=FollowRequest.Status.ACCEPTED,
            ).exists()
        )
        self.assertContains(response, "could not reach remote node")
        mock_send.assert_called_once()

    @patch("social.views.send_follow_to_remote_author", return_value=True)
    def test_remote_follow_pending_request_upgrades_to_accepted_and_resends(self, mock_send):
        """If a PENDING follow request already exists, it is upgraded to ACCEPTED and re-sent."""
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
            msg_summary="pending",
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
        self.assertContains(response, "Follow request re-sent to Remote User")
        mock_send.assert_called_once()

        fr = FollowRequest.objects.get(actor=self.local_author, object=remote_author)
        self.assertEqual(fr.status, FollowRequest.Status.ACCEPTED)

    def test_inbox_rejects_session_user_cannot_post_to_inbox(self):
        """The inbox only accepts node-authenticated requests, not regular session users."""
        payload = {
            "type": "Follow",
            "id": "http://unknown.test/api/authors/abc/follow/local",
            "actor": "http://unknown.test/api/authors/abc",
            "object": self.local_author.fqid,
        }

        # local_user is logged in via session — but inbox requires node Basic Auth
        response = self.client.post(
            self.inbox_url,
            data=payload,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(FollowRequest.objects.count(), 0)

    def test_inbox_accepts_known_node_follow_and_creates_follow_request(self):
        Node.objects.create(
            host="http://remote.test",
            api_base="http://remote.test/api/",
            display_name="Remote Node",
            is_active=True,
            is_approved=True,
            inbound_username=self.INBOX_NODE_USER,
            inbound_password=self.INBOX_NODE_PASS,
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
            HTTP_AUTHORIZATION=self._inbox_auth(),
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
            inbound_username=self.INBOX_NODE_USER,
            inbound_password=self.INBOX_NODE_PASS,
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
            HTTP_AUTHORIZATION=self._inbox_auth(),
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
            inbound_username=self.INBOX_NODE_USER,
            inbound_password=self.INBOX_NODE_PASS,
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
            HTTP_AUTHORIZATION=self._inbox_auth(),
        )

        self.assertEqual(response.status_code, 200)
        # Duplicate posts are handled as updates, not duplicates
        self.assertIn(response.json()["detail"], ["Post updated.", "Post already exists."])
        self.assertEqual(Entry.objects.filter(fqid=entry_fqid).count(), 1)

    # ── Inbox: refollow after accepted follow ────────────────────────────────

    def _make_node(self):
        return Node.objects.create(
            host="http://remote.test",
            api_base="http://remote.test/api/",
            display_name="Remote Node",
            is_active=True,
            is_approved=True,
            inbound_username=self.INBOX_NODE_USER,
            inbound_password=self.INBOX_NODE_PASS,
        )

    def _make_remote_actor(self, fqid="http://remote.test/api/authors/actor1"):
        return Author.objects.create(
            display_name="Remote Actor",
            host="http://remote.test/",
            fqid=fqid,
            is_local=False,
        )

    def test_inbox_refollow_after_accepted_resets_to_pending(self):
        """
        Test 1: If a remote actor follows, is accepted (ACCEPTED), then sends
        a Follow again (re-follow after unfollow), the inbox must reset the row
        to PENDING instead of returning 'already exists'.
        """
        self._make_node()
        remote_actor = self._make_remote_actor()

        # Pre-existing ACCEPTED follow row (actor followed us and we accepted)
        FollowRequest.objects.create(
            fqid=f"http://remote.test/api/authors/actor1/follow/{self.local_author.fqid}",
            actor=remote_actor,
            object=self.local_author,
            status=FollowRequest.Status.ACCEPTED,
        )

        # Remote actor re-follows (sends Follow to our inbox)
        payload = {
            "type": "Follow",
            "id": "http://remote.test/api/authors/actor1/follow/local-v2",
            "actor": remote_actor.fqid,
            "object": self.local_author.fqid,
        }
        response = self.client.post(
            self.inbox_url,
            data=payload,
            content_type="application/json",
            HTTP_AUTHORIZATION=self._inbox_auth(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["detail"], "Follow request received.")

        # Row must be reset to PENDING, not ACCEPTED
        fr = FollowRequest.objects.get(actor=remote_actor, object=self.local_author)
        self.assertEqual(fr.status, FollowRequest.Status.PENDING)

    def test_inbox_refollow_no_duplicate_rows(self):
        """
        Test 2: Re-following should never create a second FollowRequest row.
        There must remain exactly one row, now in PENDING state.
        """
        self._make_node()
        remote_actor = self._make_remote_actor(fqid="http://remote.test/api/authors/actor2")

        FollowRequest.objects.create(
            fqid=f"http://remote.test/api/authors/actor2/follow/{self.local_author.fqid}",
            actor=remote_actor,
            object=self.local_author,
            status=FollowRequest.Status.ACCEPTED,
        )

        payload = {
            "type": "Follow",
            "id": "http://remote.test/api/authors/actor2/follow/local-v2",
            "actor": remote_actor.fqid,
            "object": self.local_author.fqid,
        }
        self.client.post(
            self.inbox_url,
            data=payload,
            content_type="application/json",
            HTTP_AUTHORIZATION=self._inbox_auth(),
        )

        self.assertEqual(
            FollowRequest.objects.filter(actor=remote_actor, object=self.local_author).count(), 1
        )

    def test_stale_accepted_row_not_visible_in_followers_after_refollow(self):
        """
        Test 3: After the re-follow resets to PENDING, the actor must no longer
        appear in the /followers/ list (which only returns ACCEPTED follows).
        """
        self._make_node()
        remote_actor = self._make_remote_actor(fqid="http://remote.test/api/authors/actor3")

        FollowRequest.objects.create(
            fqid=f"http://remote.test/api/authors/actor3/follow/{self.local_author.fqid}",
            actor=remote_actor,
            object=self.local_author,
            status=FollowRequest.Status.ACCEPTED,
        )

        # Re-follow via inbox
        payload = {
            "type": "Follow",
            "id": "http://remote.test/api/authors/actor3/follow/local-v2",
            "actor": remote_actor.fqid,
            "object": self.local_author.fqid,
        }
        self.client.post(
            self.inbox_url,
            data=payload,
            content_type="application/json",
            HTTP_AUTHORIZATION=self._inbox_auth(),
        )

        # Followers endpoint must no longer list them (row is PENDING, not ACCEPTED)
        followers_url = reverse("followers-list", kwargs={"author_id": self.local_author.id})
        resp = self.client.get(followers_url)
        self.assertEqual(resp.status_code, 200)
        follower_fqids = [f["id"] for f in resp.json().get("followers", [])]
        self.assertNotIn(remote_actor.fqid, follower_fqids)

    def test_unfollow_delete_then_refollow_via_inbox_creates_fresh_pending(self):
        """
        Test 4: Full flow — accepted follow, DELETE unfollow (removes row), re-follow via inbox.
        Must create exactly one fresh PENDING request with no stale ACCEPTED row.
        """
        self._make_node()
        remote_actor = self._make_remote_actor(fqid="http://remote.test/api/authors/actor4")

        # Accepted follow exists
        FollowRequest.objects.create(
            fqid=f"http://remote.test/api/authors/actor4/follow/{self.local_author.fqid}",
            actor=remote_actor,
            object=self.local_author,
            status=FollowRequest.Status.ACCEPTED,
        )

        # Step 1: remote actor unfollows us via DELETE /followers/
        followers_detail_url = reverse(
            "follower-detail",
            kwargs={"author_id": self.local_author.id, "follower_id": remote_actor.fqid},
        )
        self.client.force_login(self.local_user)
        del_resp = self.client.delete(followers_detail_url)
        self.assertIn(del_resp.status_code, [204, 404])

        # Row must be gone
        self.assertFalse(
            FollowRequest.objects.filter(actor=remote_actor, object=self.local_author).exists()
        )

        # Step 2: remote re-follows via inbox
        payload = {
            "type": "Follow",
            "id": "http://remote.test/api/authors/actor4/follow/local-v2",
            "actor": remote_actor.fqid,
            "object": self.local_author.fqid,
        }
        resp = self.client.post(
            self.inbox_url,
            data=payload,
            content_type="application/json",
            HTTP_AUTHORIZATION=self._inbox_auth(),
        )
        self.assertIn(resp.status_code, [200, 201])

        # Exactly one PENDING row
        rows = FollowRequest.objects.filter(actor=remote_actor, object=self.local_author)
        self.assertEqual(rows.count(), 1)
        self.assertEqual(rows.first().status, FollowRequest.Status.PENDING)

    # ── Unfollow / Refollow (outbound) ──────────────────────────────────────

    @patch("social.views.send_unfollow_to_remote_author", return_value=True)
    @patch("social.views.send_follow_to_remote_author", return_value=True)
    def test_first_time_follow_does_not_send_unfollow(self, mock_follow, mock_unfollow):
        """A brand-new follow must not trigger an unfollow call to the remote node."""
        response = self.client.post(
            self.search_url,
            {
                "remote_author_id": "http://remote.test/api/authors/newfollow",
                "remote_author_display_name": "New Remote",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        mock_follow.assert_called_once()
        mock_unfollow.assert_not_called()

    @patch("social.views.send_unfollow_to_remote_author", return_value=True)
    def test_unfollow_deletes_follow_request_row(self, mock_unfollow):
        """Unfollowing a remote author must delete the FollowRequest row entirely."""
        remote_author = Author.objects.create(
            display_name="Remote Del",
            host="http://remote.test/",
            fqid="http://remote.test/api/authors/del1",
            is_local=False,
        )
        FollowRequest.objects.create(
            fqid=f"http://127.0.0.1:8000/api/authors/{remote_author.id}/followers/{self.local_author.id}",
            actor=self.local_author,
            object=remote_author,
            status=FollowRequest.Status.ACCEPTED,
        )

        self.client.post(
            reverse("unfollow-author", kwargs={"author_id": remote_author.id}),
            follow=True,
        )

        self.assertFalse(
            FollowRequest.objects.filter(actor=self.local_author, object=remote_author).exists()
        )

    @patch("social.views.send_unfollow_to_remote_author", return_value=True)
    @patch("social.views.send_follow_to_remote_author", return_value=True)
    def test_unfollow_then_refollow_creates_accepted_request(self, mock_follow, mock_unfollow):
        """
        After unfollow+refollow there must be exactly one ACCEPTED FollowRequest,
        and send_unfollow must only be called once (from the unfollow step, not refollow).
        """
        remote_author = Author.objects.create(
            display_name="Remote Cycle",
            host="http://remote.test/",
            fqid="http://remote.test/api/authors/cycle1",
            is_local=False,
        )
        FollowRequest.objects.create(
            fqid=f"http://127.0.0.1:8000/api/authors/{remote_author.id}/followers/{self.local_author.id}",
            actor=self.local_author,
            object=remote_author,
            status=FollowRequest.Status.ACCEPTED,
        )

        # Step 1: unfollow
        self.client.post(
            reverse("unfollow-author", kwargs={"author_id": remote_author.id}),
            follow=True,
        )
        mock_unfollow.assert_called_once_with(self.local_author, remote_author)
        self.assertFalse(
            FollowRequest.objects.filter(actor=self.local_author, object=remote_author).exists()
        )

        # Step 2: re-follow
        self.client.post(
            self.search_url,
            {
                "remote_author_id": remote_author.fqid,
                "remote_author_display_name": remote_author.display_name,
            },
            follow=True,
        )

        # send_unfollow must NOT have been called a second time
        self.assertEqual(mock_unfollow.call_count, 1)
        mock_follow.assert_called_once_with(self.local_author, remote_author)

        # After a successful send, status is ACCEPTED (optimistic follow)
        accepted = FollowRequest.objects.filter(
            actor=self.local_author,
            object=remote_author,
            status=FollowRequest.Status.ACCEPTED,
        )
        self.assertEqual(accepted.count(), 1)

    @patch("social.views.send_unfollow_to_remote_author", return_value=True)
    @patch("social.views.send_follow_to_remote_author", return_value=True)
    def test_no_duplicate_requests_after_double_refollow(self, mock_follow, mock_unfollow):
        """Even if refollow is triggered twice, only one row must exist."""
        remote_author = Author.objects.create(
            display_name="Remote Dup",
            host="http://remote.test/",
            fqid="http://remote.test/api/authors/dup1",
            is_local=False,
        )
        FollowRequest.objects.create(
            fqid=f"http://127.0.0.1:8000/api/authors/{remote_author.id}/followers/{self.local_author.id}",
            actor=self.local_author,
            object=remote_author,
            status=FollowRequest.Status.ACCEPTED,
        )

        # unfollow
        self.client.post(reverse("unfollow-author", kwargs={"author_id": remote_author.id}), follow=True)

        follow_payload = {
            "remote_author_id": remote_author.fqid,
            "remote_author_display_name": remote_author.display_name,
        }

        # first re-follow → creates ACCEPTED
        self.client.post(self.search_url, follow_payload, follow=True)
        # second re-follow attempt → already ACCEPTED, returns "You are already following"
        self.client.post(self.search_url, follow_payload, follow=True)

        self.assertEqual(
            FollowRequest.objects.filter(actor=self.local_author, object=remote_author).count(),
            1,
        )
        self.assertEqual(
            FollowRequest.objects.get(actor=self.local_author, object=remote_author).status,
            FollowRequest.Status.ACCEPTED,
        )
