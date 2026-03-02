import json
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from social.models import Author, FollowRequest
from unittest import skip

class InboxAPITests(TestCase):
    def setUp(self):
        """Set up authenticated authors for API interaction"""
        self.alice_user = User.objects.create_user(username="alice", password="password")
        self.alice = Author.objects.get(user=self.alice_user)

        self.bob_user = User.objects.create_user(username="bob", password="password")
        self.bob = Author.objects.get(user=self.bob_user)
        
        #Charlie - Unauthenticated user for negative test cases
        self.charlie_user = User.objects.create_user(username="charlie", password="password")
        self.charlie = Author.objects.get(user=self.charlie_user)

    def test_api_can_list_follow_requests(self):
        """US/39: Verify the API returns the list of pending requests for the author"""
        FollowRequest.objects.create(actor=self.bob, object=self.alice)
        url = reverse("follow-request-list", kwargs={"author_id": self.alice.id})
        
        self.client.force_login(self.alice_user)
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        #Verify the serialization includes Bob's display name
        self.assertContains(response, self.bob.display_name)

    def test_api_create_follow_request(self):
        """US/36: Verify creating a follow request via POST to the list endpoint"""
        url = reverse("follow-request-list", kwargs={"author_id": self.alice.id})
        
        data = {
            "actor": self.bob.fqid,
            "object": self.alice.fqid
        }

        self.client.force_login(self.bob_user)
        response = self.client.post(
            url, 
            data=json.dumps(data), 
            content_type="application/json"
        )

        #Should return 201 Created and the request should exist in the database
        self.assertEqual(response.status_code, 201)
        self.assertTrue(FollowRequest.objects.filter(actor=self.bob, object=self.alice).exists())

    def test_unauthorized_user_cannot_accept_request(self):
        """Feedback: Ensure only the target author can accept a follow request."""
        req = FollowRequest.objects.create(actor=self.bob, object=self.alice)
        url = reverse("follow-request-accept", kwargs={"author_id": self.alice.id, "id": req.id})

        #Charlie tries to accept Bob's request to Alice
        self.client.force_login(self.charlie_user)
        response = self.client.post(url)
        
        self.assertIn(response.status_code, [403, 404])
        req.refresh_from_db()
        self.assertEqual(req.status, FollowRequest.Status.PENDING)

    def test_api_accept_request_forms_relationship(self):
        """Verify that the accept endpoint actually updates the relationship"""
        req = FollowRequest.objects.create(actor=self.bob, object=self.alice)
        url = reverse("follow-request-accept", kwargs={"author_id": self.alice.id, "id": req.id})

        self.client.force_login(self.alice_user)
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, 200)
        req.refresh_from_db()
        self.assertEqual(req.status, FollowRequest.Status.ACCEPTED)

    def test_api_reject_request_deletes_or_updates(self):
        """Verify the reject endpoint behaviour"""
        req = FollowRequest.objects.create(actor=self.bob, object=self.alice)
        url = reverse("follow-request-reject", kwargs={"author_id": self.alice.id, "id": req.id})

        self.client.force_login(self.alice_user)
        self.client.post(url)
        
        #check for deletion or marked as rejected
        req.refresh_from_db()
        self.assertEqual(req.status, FollowRequest.Status.REJECTED)

    @skip("Pending implementation")
    def test_inbox_receives_follow_activity(self):
        """US/36: API must create a FollowRequest when a Follow JSON is POSTed to the inbox"""
        url = f"/api/authors/{self.alice.id}/inbox/" 
        
        follow_data = {
            "type": "Follow",
            "summary": "Bob wants to follow Alice",
            "actor": self.bob.fqid,
            "object": self.alice.fqid
        }
        
        self.client.force_login(self.bob_user)
        response = self.client.post(
            url, 
            data=json.dumps(follow_data), 
            content_type="application/json"
        )
        
        self.assertEqual(response.status_code, 201)
        
        #Verify The relationship is actually formed in the DB
        self.assertTrue(FollowRequest.objects.filter(
            actor=self.bob, 
            object=self.alice
        ).exists())
        
        #Verify it is initially PENDING
        req = FollowRequest.objects.get(actor=self.bob, object=self.alice)
        self.assertEqual(req.status, FollowRequest.Status.PENDING)
    
    @skip("Pending implementation")
    def test_inbox_requires_auth(self):
        """Unauthenticated users cannot send follows to the inbox"""
        url = f"/api/authors/{self.alice.id}/inbox/"
        data = {"type": "Follow", "actor": self.bob.fqid, "object": self.alice.fqid}
        
        response = self.client.post(url, data=json.dumps(data), content_type="application/json")
        
        self.assertIn(response.status_code, [401, 403])

    @skip("Pending implementation")
    def test_inbox_rejects_malformed_follow(self):
        """API should reject JSON missing the 'actor' or 'object'"""
        url = f"/api/authors/{self.alice.id}/inbox/"
        bad_data = {"type": "Follow"}
        
        self.client.force_login(self.bob_user)
        response = self.client.post(url, data=json.dumps(bad_data), content_type="application/json")
        
        self.assertEqual(response.status_code, 400)