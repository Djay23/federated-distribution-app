from django.test import TestCase
from django.contrib.auth.models import User
from social.models import Author, FollowRequest

class FollowRequestModelTests(TestCase):
    def setUp(self):
        #Create two local authors
        self.alice_user = User.objects.create_user(username="alice", password="password")
        self.alice = Author.objects.get(user=self.alice_user)
        
        self.bob_user = User.objects.create_user(username="bob", password="password")
        self.bob = Author.objects.get(user=self.bob_user)

    def test_create_follow_request(self):
        """US/39: Verify follow requests can be created with PENDING status."""
        req = FollowRequest.objects.create(actor=self.bob, object=self.alice)
        self.assertEqual(req.status, FollowRequest.Status.PENDING)
        self.assertEqual(self.alice.receive_follow_requests.count(), 1)

    def test_unique_follow_request_constraint(self):
        """Verify the Meta constraint: actor can only send one request to an object."""
        FollowRequest.objects.create(actor=self.bob, object=self.alice)
        with self.assertRaises(Exception):
            FollowRequest.objects.create(actor=self.bob, object=self.alice)

    def test_approve_follow_request(self):
        """US/38: Verify status update to ACCEPTED."""
        req = FollowRequest.objects.create(actor=self.bob, object=self.alice)
        req.status = FollowRequest.Status.ACCEPTED
        req.save()
        self.assertEqual(
            FollowRequest.objects.get(id=req.id).status, 
            FollowRequest.Status.ACCEPTED
        )