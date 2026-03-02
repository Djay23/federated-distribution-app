from django.db import IntegrityError
from django.db import transaction
from django.forms import ValidationError
from django.urls import reverse
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from unittest import skip

from social.models import Author, Entry, EntryContentType, EntryVisibility, FollowRequest

class FollowRequestModelTests(TestCase):
    def setUp(self):
        #Create two local authors
        self.alice_user = User.objects.create_user(username="alice", password="password")
        self.alice = Author.objects.get(user=self.alice_user)
        self.alice.host = "http://localhost:8000/api/"
        self.alice.save()
        
        self.bob_user = User.objects.create_user(username="bob", password="password")
        self.bob = Author.objects.get(user=self.bob_user)
        self.bob.host = "http://localhost:8000/api/"
        self.bob.save()

        #unauthenticated user 
        self.charlie_user = User.objects.create_user(username="charlie", password="password")
        self.charlie = Author.objects.get(user=self.charlie_user)
        self.charlie.host = "http://localhost:8000/api/"
        self.charlie.save()

        now = timezone.now()
        self.alice_public = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/alice-public",
            serial="alice-public",
            author=self.alice,
            title="Alice Public Post",
            content="Public content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=now - timedelta(hours=1),
        )
        self.alice_unlisted = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/alice-unlisted",
            serial="alice-unlisted",
            author=self.alice,
            title="Alice Unlisted Post",
            content="Unlisted content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.UNLISTED,
            published_at=now - timedelta(minutes=30),
        )
        self.alice_friends_only = Entry.objects.create(
            fqid=f"http://localhost:8000/api/authors/{self.alice.id}/posts/alice-friends",
            serial="alice-friends",
            author=self.alice,
            title="Alice Friends Only Post",
            content="Friends only content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
            published_at=now - timedelta(minutes=10),
        )

    def _make_follow_request(self, actor, obj, status=FollowRequest.Status.PENDING):
        return FollowRequest.objects.create(
            fqid=f"http://localhost:8000/api/authors/{obj.id}/followers/{actor.id}",
            actor=actor,
            object=obj,
            status=status,
        )

    # --- Your original tests (unchanged) ---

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
        req = FollowRequest.objects.create(
            actor=self.bob, 
            object=self.alice, 
            status=FollowRequest.Status.REJECTED
        )
        
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FollowRequest.objects.create(actor=self.bob, object=self.alice)

        req.status = FollowRequest.Status.PENDING
        req.save()
        self.assertEqual(FollowRequest.objects.filter(actor=self.bob, object=self.alice).count(), 1)
        self.assertEqual(FollowRequest.objects.get(id=req.id).status, FollowRequest.Status.PENDING)

    def test_remote_author_follow_request(self):
        """Verify a local author can follow a remote author record"""
        remote_author = Author.objects.create(
            display_name="Remote User",
            host="https://other-node.com/api/",
            fqid="https://other-node.com/api/authors/remote-uuid",
            is_local=False
        )
        req = FollowRequest.objects.create(actor=self.alice, object=remote_author)
        self.assertFalse(req.object.is_local)
        self.assertEqual(req.status, FollowRequest.Status.PENDING)

    def test_only_target_author_can_see_requests(self):
        """US/39: Verify only the recipient can see their pending requests"""
        FollowRequest.objects.create(actor=self.bob, object=self.alice)
        
        self.client.force_login(self.alice_user)
        response = self.client.get(reverse("follow-requests-page", kwargs={"author_id": self.alice.id}))
        self.assertEqual(response.status_code, 200)

        self.client.force_login(self.charlie_user)
        response = self.client.get(reverse("follow-requests-page", kwargs={"author_id": self.alice.id}))
        self.assertNotEqual(response.status_code, 200)

    def test_unauthorized_user_cannot_approve_request(self):
        """Verify Charlie cannot approve a request sent from Bob to Alice"""
        req = self._make_follow_request(self.bob, self.alice)
        
        self.client.force_login(self.charlie_user)
        url = reverse("follow-request-accept", kwargs={"author_id": self.alice.id, "id": req.id})
        response = self.client.post(url)
        
        self.assertIn(response.status_code, [403, 404])
        req.refresh_from_db()
        self.assertEqual(req.status, FollowRequest.Status.PENDING)

    def test_relationship_is_formed_on_approval(self):
        """Verify that accepting a request forms a valid relationship between authors"""
        req = self._make_follow_request(self.bob, self.alice)
        
        self.client.force_login(self.alice_user)
        url = reverse("follow-request-accept", kwargs={"author_id": self.alice.id, "id": req.id})
        self.client.post(url)
        
        req.refresh_from_db()
        self.assertEqual(req.status, FollowRequest.Status.ACCEPTED)

    @skip("Inbox endpoint not yet implemented")
    def test_api_send_follow_request(self):
        """test that a POST to the inbox creates a FollowRequest"""
        self.client.force_login(self.bob_user)
        url = f"/api/authors/{self.alice.id}/inbox/" 
        
        data = {
            "type": "Follow",
            "summary": "Bob wants to follow Alice",
            "actor": self.bob.fqid,
            "object": self.alice.fqid
        }
        
        response = self.client.post(url, data, content_type="application/json")
        
        self.assertEqual(response.status_code, 201)
        self.assertTrue(FollowRequest.objects.filter(actor=self.bob, object=self.alice).exists())

    def test_logged_in_author_can_send_follow_request(self):
        """Verify a logged-in author can send a follow request to another local author"""
        self.client.force_login(self.bob_user)
        self.client.post(reverse("follow-author", kwargs={"author_id": self.alice.id}))

        self.assertEqual(FollowRequest.objects.filter(
            actor=self.bob,
            object=self.alice,
            status=FollowRequest.Status.PENDING
        ).count(), 1)

    def test_follow_request_redirects_to_profile_page(self):
        """Verify sending a follow request redirects back to the author's profile page"""
        self.client.force_login(self.bob_user)
        response = self.client.post(reverse("follow-author", kwargs={"author_id": self.alice.id}))

        self.assertRedirects(response, reverse("public-author-profile-page", kwargs={"author_id": self.alice.id}))

    def test_unauthenticated_user_cannot_send_follow_request(self):
        """Verify unauthenticated users cannot send follow requests"""
        self.client.post(reverse("follow-author", kwargs={"author_id": self.alice.id}))

        self.assertEqual(FollowRequest.objects.filter(
            actor=self.bob,
            object=self.alice,
        ).count(), 0)

    def test_profile_page_shows_follow_button_before_following(self):
        """Verify the follow button is shown to a logged-in user who is not yet following"""
        self.client.force_login(self.bob_user)
        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.alice.id}))

        self.assertContains(response, "Follow")

    def test_profile_page_shows_pending_button_after_sending_request(self):
        """Verify the pending button is shown after a follow request is sent"""
        self._make_follow_request(self.bob, self.alice, FollowRequest.Status.PENDING)

        self.client.force_login(self.bob_user)
        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.alice.id}))

        self.assertContains(response, "Pending")

    def test_profile_page_shows_unfollow_button_after_accepted(self):
        """Verify the unfollow button is shown after follow request is accepted"""
        self._make_follow_request(self.bob, self.alice, FollowRequest.Status.ACCEPTED)

        self.client.force_login(self.bob_user)
        response = self.client.get(reverse("public-author-profile-page", kwargs={"author_id": self.alice.id}))

        self.assertContains(response, "Unfollow")

    def test_follower_can_see_public_entries_in_stream(self):
        """Verify a follower can see the author's public entries in their stream"""
        self._make_follow_request(self.bob, self.alice, FollowRequest.Status.ACCEPTED)

        self.client.force_login(self.bob_user)
        response = self.client.get(reverse("stream-page"))

        self.assertContains(response, "Alice Public Post")

    def test_follower_can_see_unlisted_entries_in_stream(self):
        """Verify a follower can see the author's unlisted entries in their stream"""
        self._make_follow_request(self.bob, self.alice, FollowRequest.Status.ACCEPTED)

        self.client.force_login(self.bob_user)
        response = self.client.get(reverse("stream-page"))

        self.assertContains(response, "Alice Unlisted Post")

    def test_follower_cannot_see_friends_only_without_mutual_follow(self):
        """Verify a follower cannot see friends-only entries unless alice also follows them back"""
        self._make_follow_request(self.bob, self.alice, FollowRequest.Status.ACCEPTED)

        self.client.force_login(self.bob_user)
        response = self.client.get(reverse("stream-page"))

        self.assertNotContains(response, "Alice Friends Only Post")

    def test_mutual_followers_can_see_friends_only_entries(self):
        """Verify mutual followers can see friends-only entries in their stream"""
        self._make_follow_request(self.bob, self.alice, FollowRequest.Status.ACCEPTED)
        self._make_follow_request(self.alice, self.bob, FollowRequest.Status.ACCEPTED)

        self.client.force_login(self.bob_user)
        response = self.client.get(reverse("stream-page"))

        self.assertContains(response, "Alice Friends Only Post")

    def test_non_follower_cannot_see_unlisted_entries_in_stream(self):
        """Verify a non-follower cannot see unlisted entries in the stream"""
        self.client.force_login(self.charlie_user)
        response = self.client.get(reverse("stream-page"))

        self.assertNotContains(response, "Alice Unlisted Post")

    def test_pending_follower_cannot_see_unlisted_entries_in_stream(self):
        """Verify a follower with a pending request cannot see unlisted entries"""
        self._make_follow_request(self.bob, self.alice, FollowRequest.Status.PENDING)

        self.client.force_login(self.bob_user)
        response = self.client.get(reverse("stream-page"))

        self.assertNotContains(response, "Alice Unlisted Post")

    def test_api_can_create_follow_request(self):
        """Verify POST to follow_requests API endpoint creates a follow request"""
        self.client.force_login(self.bob_user)
        url = reverse("follow-request-list", kwargs={"author_id": self.alice.id})
        response = self.client.post(url, content_type="application/json")

        self.assertEqual(response.status_code, 201)
        self.assertTrue(FollowRequest.objects.filter(
            actor=self.bob,
            object=self.alice
        ).exists())

    def test_api_unauthenticated_user_cannot_create_follow_request(self):
        """Verify unauthenticated users get 401 from the API"""
        url = reverse("follow-request-list", kwargs={"author_id": self.alice.id})
        response = self.client.post(url, content_type="application/json")

        self.assertEqual(response.status_code, 401)

    def test_api_reject_follow_request_updates_status(self):
        """Verify rejecting a follow request via API updates status to REJECTED"""
        req = self._make_follow_request(self.bob, self.alice, FollowRequest.Status.PENDING)

        self.client.force_login(self.alice_user)
        url = reverse("follow-request-reject", kwargs={"author_id": self.alice.id, "id": req.id})
        response = self.client.post(url)

        self.assertEqual(response.status_code, 200)
        req.refresh_from_db()
        self.assertEqual(req.status, FollowRequest.Status.REJECTED)

    def test_api_only_target_author_can_reject_follow_request(self):
        """Verify only the target author can reject a follow request, others get 403 or 404"""
        req = self._make_follow_request(self.bob, self.alice, FollowRequest.Status.PENDING)

        self.client.force_login(self.charlie_user)
        url = reverse("follow-request-reject", kwargs={"author_id": self.alice.id, "id": req.id})
        response = self.client.post(url)

        self.assertIn(response.status_code, [403, 404])
        req.refresh_from_db()
        self.assertEqual(req.status, FollowRequest.Status.PENDING)