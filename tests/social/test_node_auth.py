import base64
import json
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

from social.models import Author, Node, FollowRequest


class NodeToNodeAuthTests(TestCase):
    """US/57: As a node admin, node to node connections can be authenticated with HTTP Basic Auth"""

    def setUp(self):
        #Local author to receive inbox messages
        self.alice_user = User.objects.create_user(username="alice", password="pass123")
        self.alice = Author.objects.get(user=self.alice_user)
        self.alice.is_local = True
        self.alice.host = "http://localhost:8000/api/"
        self.alice.save()

        #Remote author sending messages
        self.remote_author = Author.objects.create(
            display_name="Remote Bob",
            host="https://remote-node.example/api/",
            fqid="https://remote-node.example/api/authors/remote-bob",
            is_local=False,
        )

        #Approved node with credentials
        self.approved_node = Node.objects.create(
            host="https://remote-node.example/",
            api_base="https://remote-node.example/api/",
            display_name="Remote Node",
            is_active=True,
            is_approved=True,
            inbound_username="remote_user",
            inbound_password="remote_pass",
            outbound_username="our_user",
            outbound_password="our_pass",
        )

        self.inbox_url = f"/api/authors/{self.alice.id}/inbox/"

    def _basic_auth_header(self, username, password):
        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
        return f"Basic {credentials}"

    def _follow_payload(self):
        return {
            "type": "Follow",
            "actor": self.remote_author.fqid,
            "object": self.alice.fqid,
        }

    
    #Authentication tests
    def test_inbox_accepts_valid_basic_auth_from_approved_node(self):
        """Verify inbox accepts requests with valid Basic Auth credentials from approved node"""
        response = self.client.post(
            self.inbox_url,
            data=json.dumps(self._follow_payload()),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("remote_user", "remote_pass"),
        )
        self.assertEqual(response.status_code, 201)

    def test_inbox_rejects_request_with_no_auth(self):
        """Verify inbox rejects requests with no authentication"""
        response = self.client.post(
            self.inbox_url,
            data=json.dumps(self._follow_payload()),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_inbox_rejects_wrong_password(self):
        """Verify inbox rejects requests with incorrect password"""
        response = self.client.post(
            self.inbox_url,
            data=json.dumps(self._follow_payload()),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("remote_user", "wrong_password"),
        )
        self.assertEqual(response.status_code, 401)

    def test_inbox_rejects_wrong_username(self):
        """Verify inbox rejects requests with incorrect username"""
        response = self.client.post(
            self.inbox_url,
            data=json.dumps(self._follow_payload()),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("wrong_user", "remote_pass"),
        )
        self.assertEqual(response.status_code, 401)

    def test_inbox_rejects_inactive_node(self):
        """Verify inbox rejects requests from inactive nodes"""
        self.approved_node.is_active = False
        self.approved_node.save()

        response = self.client.post(
            self.inbox_url,
            data=json.dumps(self._follow_payload()),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("remote_user", "remote_pass"),
        )
        self.assertEqual(response.status_code, 401)

    def test_inbox_rejects_unapproved_node(self):
        """Verify inbox rejects requests from unapproved nodes"""
        self.approved_node.is_approved = False
        self.approved_node.save()

        response = self.client.post(
            self.inbox_url,
            data=json.dumps(self._follow_payload()),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("remote_user", "remote_pass"),
        )
        self.assertEqual(response.status_code, 401)

    def test_inbox_rejects_non_basic_auth(self):
        """Verify inbox rejects non-Basic auth schemes like tokens"""
        response = self.client.post(
            self.inbox_url,
            data=json.dumps(self._follow_payload()),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer some-token",
        )
        self.assertEqual(response.status_code, 401)

    def test_inbox_rejects_malformed_basic_auth(self):
        """Verify inbox rejects malformed Basic Auth headers"""
        response = self.client.post(
            self.inbox_url,
            data=json.dumps(self._follow_payload()),
            content_type="application/json",
            HTTP_AUTHORIZATION="Basic not-valid-base64!",
        )
        self.assertEqual(response.status_code, 401)

    #Tests for valid authenticated requests
    def test_authenticated_node_can_send_follow_activity(self):
        """Verify an authenticated node can send a Follow activity to inbox"""
        response = self.client.post(
            self.inbox_url,
            data=json.dumps(self._follow_payload()),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("remote_user", "remote_pass"),
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(FollowRequest.objects.filter(
            actor=self.remote_author,
            object=self.alice,
            status=FollowRequest.Status.PENDING,
        ).exists())
    '''
    def test_inbox_reopens_rejected_follow_request(self):
        """A new follow after rejection should become pending again instead of being ignored."""
        follow_request = FollowRequest.objects.create(
            actor=self.remote_author,
            object=self.alice,
            status=FollowRequest.Status.REJECTED,
            fqid=f"{self.remote_author.fqid}/follow/{self.alice.fqid}",
        )

        response = self.client.post(
            self.inbox_url,
            data=json.dumps(self._follow_payload()),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("remote_user", "remote_pass"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(FollowRequest.objects.filter(actor=self.remote_author, object=self.alice).count(), 1)

        follow_request.refresh_from_db()
        self.assertEqual(follow_request.status, FollowRequest.Status.PENDING)
    '''
    '''
    def test_authenticated_node_cannot_send_unsupported_activity(self):
        """Verify unsupported activity types return 400"""
        data = {
            "type": "Like",
            "actor": self.remote_author.fqid,
            "object": self.alice.fqid,
        }
        response = self.client.post(
            self.inbox_url,
            data=json.dumps(data),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("remote_user", "remote_pass"),
        )
        self.assertEqual(response.status_code, 400)
    '''
    def test_inbox_rejects_missing_activity_type(self):
        """Verify requests missing the type field return 400"""
        data = {
            "actor": self.remote_author.fqid,
            "object": self.alice.fqid,
        }
        response = self.client.post(
            self.inbox_url,
            data=json.dumps(data),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("remote_user", "remote_pass"),
        )
        self.assertEqual(response.status_code, 400)
