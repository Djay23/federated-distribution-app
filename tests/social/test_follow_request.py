from django.db import IntegrityError
from django.db import transaction
from django.forms import ValidationError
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
        """US/39: Verify follow requests can be created with PENDING status"""
        req = FollowRequest.objects.create(actor=self.bob, object=self.alice)
        self.assertEqual(req.status, FollowRequest.Status.PENDING)
        self.assertEqual(self.alice.receive_follow_requests.count(), 1)

    def test_unique_follow_request_constraint(self):
        """Actor can only send one request to an object"""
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
    
    def test_prevent_self_follow(self):
        """An author should not be able to follow themselves"""
        req = FollowRequest(actor=self.alice, object=self.alice)
        try:
            req.full_clean()
        except ValidationError:
            pass

    def test_follow_request_deletion_on_author_removal(self):
        """Follow requests should be deleted if the actor is removed"""
        FollowRequest.objects.create(actor=self.bob, object=self.alice)
        self.assertEqual(FollowRequest.objects.count(), 1)
        
        self.bob.delete()
        self.assertEqual(FollowRequest.objects.count(), 0)

    def test_resending_rejected_request_logic(self):
        """Verify behaviour when a user tries to follow after being Rejected"""
        #Initial request is rejected
        req = FollowRequest.objects.create(
            actor=self.bob, 
            object=self.alice, 
            status=FollowRequest.Status.REJECTED
        )
        
        #Bob tries to follow Alice again. Duplicate request should not be created, while previous request should be updated to PENDING
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FollowRequest.objects.create(actor=self.bob, object=self.alice)

        #Existing row should be updated instead of a new one created
        req.status = FollowRequest.Status.PENDING
        req.save()
        self.assertEqual(FollowRequest.objects.filter(actor=self.bob, object=self.alice).count(), 1)
        self.assertEqual(FollowRequest.objects.get(id=req.id).status, FollowRequest.Status.PENDING)
        
    def test_remote_author_follow_request(self):
        """Verify a local author can follow a remote author record"""
        #Future implementation for part 3/4
        remote_author = Author.objects.create(
            display_name="Remote User",
            host="https://other-node.com/api/",
            fqid="https://other-node.com/api/authors/remote-uuid",
            is_local=False
        )
        req = FollowRequest.objects.create(actor=self.alice, object=remote_author)
        self.assertFalse(req.object.is_local)
        self.assertEqual(req.status, FollowRequest.Status.PENDING)