from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APITestCase
import uuid

from social.models import Author, FollowRequest, Entry, EntryVisibility

class UnfriendRevokesVisibilityTests(APITestCase):
    """
    Tests for User Story: 
    1. "As an author, I want to unfriend other authors by unfollowing them,
    so that they can no longer see my friends-only entries."
    2. "As an author, if I am following another author, and they are following me 
    (only after both follow requests are approved), 
    I want us to be considered friends, so that they can see my friends-only entries."
    """

    def setUp(self):
        """Create 3 local authors with Users: A, B, C."""
        self.user_a = User.objects.create_user(username="author_a", password="password123")
        self.author_a = Author.objects.get(user=self.user_a)
        self.author_a.display_name = "Author A"
        self.author_a.is_local = True
        self.author_a.save()

        self.user_b = User.objects.create_user(username="author_b", password="password123")
        self.author_b = Author.objects.get(user=self.user_b)
        self.author_b.display_name = "Author B"
        self.author_b.is_local = True
        self.author_b.save()

        self.user_c = User.objects.create_user(username="author_c", password="password123")
        self.author_c = Author.objects.get(user=self.user_c)
        self.author_c.display_name = "Author C"
        self.author_c.is_local = True
        self.author_c.save()

    def _create_accepted_follow(self, actor, object_author):
        """Helper to directly create an accepted follow request."""
        return FollowRequest.objects.create(
            actor=actor,
            object=object_author,
            status=FollowRequest.Status.ACCEPTED,
            fqid=f"http://testserver/api/authors/{object_author.id}/followers/{actor.id}"
        )

    def test_unfollow_breaks_friendship_and_revokes_friends_only_entry_access(self):
        """Verify B can see A's friends-only post while friends, but loses access after unfollowing."""
        # 1. Establish mutual approved follow (A friends with B)
        self._create_accepted_follow(self.author_a, self.author_b)
        b_follows_a = self._create_accepted_follow(self.author_b, self.author_a)

        # 2. As A, create a FRIENDS_ONLY entry
        self.client.force_login(self.user_a)
        entry_list_url = reverse("entry-list", kwargs={"author_id": self.author_a.id})
        
        post_data = {
            "title": "My Secret Post",
            "content": "Secret content for friends only",
            "contentType": "text/plain",
            "visibility": EntryVisibility.FRIENDS_ONLY
        }
        create_resp = self.client.post(entry_list_url, post_data, format="json")
        self.assertEqual(create_resp.status_code, 201)
        post_serial = create_resp.json().get("serial") or create_resp.json().get("id").split('/')[-1]

        # 3. As B, verify B CAN see P via the `entry-detail` view
        self.client.force_login(self.user_b)
        entry_detail_url = reverse("entry-detail", kwargs={"author_id": self.author_a.id, "serial": post_serial})
        
        detail_resp_friends = self.client.get(entry_detail_url)
        self.assertEqual(detail_resp_friends.status_code, 200, "B should see A's friends-only post when they are friends.")

        # 4. As B, unfollow A (delete the B->A follow relationship)
        unfollow_url = reverse("following-detail", kwargs={
            "author_id": self.author_b.id,
            "following_fqid": self.author_a.fqid
        })
        unfollow_resp = self.client.delete(unfollow_url)
        self.assertEqual(unfollow_resp.status_code, 204)

        # 5. As B, verify B can NO LONGER see P - should 404 NOT FOUND
        detail_resp_unfriend = self.client.get(entry_detail_url)
        self.assertEqual(detail_resp_unfriend.status_code, 404, "B should receive a 404 for A's friends-only post after unfollowing/unfriending.")

        # Verify DB deleted the B->A follow
        self.assertFalse(FollowRequest.objects.filter(id=b_follows_a.id).exists())

    def test_cannot_unfollow_for_someone_else(self):
        """Verify C cannot hit the unfollow endpoint to sever B's follow of A."""
        # 1. Establish mutual follow between A and B
        self._create_accepted_follow(self.author_a, self.author_b)
        b_follows_a = self._create_accepted_follow(self.author_b, self.author_a)

        # 2. Login as C
        self.client.force_login(self.user_c)

        # 3. Attempt to unfollow on behalf of B
        unfollow_url = reverse("following-detail", kwargs={
            "author_id": self.author_b.id,
            "following_fqid": self.author_a.fqid
        })
        unfollow_resp = self.client.delete(unfollow_url)
        
        # Views.py checks author.user_id != request.user.id and returns 403
        self.assertEqual(unfollow_resp.status_code, 403)

        # 4. DB relationships remain untouched
        self.assertTrue(FollowRequest.objects.filter(id=b_follows_a.id).exists())

    def test_non_friend_cannot_see_friends_only_entry(self):
        """Verify authors without a mutual follow cannot see friends-only entries at all."""
        # A and B are not friends (no relationship)

        # 1. As A, create friends-only entry
        self.client.force_login(self.user_a)
        entry_list_url = reverse("entry-list", kwargs={"author_id": self.author_a.id})
        
        post_data = {
            "title": "Strictly Friends",
            "content": "Not for strangers",
            "contentType": "text/plain",
            "visibility": EntryVisibility.FRIENDS_ONLY
        }
        create_resp = self.client.post(entry_list_url, post_data, format="json")
        self.assertEqual(create_resp.status_code, 201)
        post_serial = create_resp.json().get("serial") or create_resp.json().get("id").split('/')[-1]

        # 2. As B, attempt to fetch A's posts via specific entry-detail route
        self.client.force_login(self.user_b)
        entry_detail_url = reverse("entry-detail", kwargs={"author_id": self.author_a.id, "serial": post_serial})
        detail_resp = self.client.get(entry_detail_url)
        
        self.assertEqual(detail_resp.status_code, 404, "Stranger B should receive a 404 for A's friends-only post.")

    def test_friends_only_visible_only_after_both_follow_requests_approved(self):
        """Verify FRIENDS_ONLY visibility requires mutual APPROVED follow requests via real API."""
        # 1. Login as Author A and create a FRIENDS_ONLY post
        self.client.force_login(self.user_a)
        entry_list_url = reverse("entry-list", kwargs={"author_id": self.author_a.id})
        
        post_data = {
            "title": "Mutual Friends Only",
            "content": "Only see this if we mutually follow each other",
            "contentType": "text/plain",
            "visibility": EntryVisibility.FRIENDS_ONLY
        }
        create_resp = self.client.post(entry_list_url, post_data, format="json")
        self.assertEqual(create_resp.status_code, 201)
        post_serial = create_resp.json().get("serial") or create_resp.json().get("id").split('/')[-1]

        # 2. Login as B (No relationship), attempt to GET post -> 404
        self.client.force_login(self.user_b)
        entry_detail_url = reverse("entry-detail", kwargs={"author_id": self.author_a.id, "serial": post_serial})
        resp_before = self.client.get(entry_detail_url)
        self.assertEqual(resp_before.status_code, 404, "B should not see post before any follow requests.")

        # 3. Establish ONE-WAY follow (A -> B)
        # a) A sends request to B
        self.client.force_login(self.user_a)
        follow_req_list_url_b = reverse("follow-request-list", kwargs={"author_id": self.author_b.id})
        req_ab_resp = self.client.post(follow_req_list_url_b)
        self.assertEqual(req_ab_resp.status_code, 201)
        req_ab_id = FollowRequest.objects.get(actor=self.author_a, object=self.author_b).id

        # b) B accepts
        self.client.force_login(self.user_b)
        req_ab_accept_url = reverse("follow-request-accept", kwargs={"author_id": self.author_b.id, "id": req_ab_id})
        accept_ab_resp = self.client.post(req_ab_accept_url)
        self.assertEqual(accept_ab_resp.status_code, 200)

        # 4. Check visibility (B GETs A's post) -> still 404
        self.client.force_login(self.user_b)
        resp_halfway = self.client.get(entry_detail_url)
        self.assertEqual(resp_halfway.status_code, 404, "B should still get 404 because follow is only one-way.")

        # 5. Establish RETURN follow (B -> A)
        # a) B sends request to A
        self.client.force_login(self.user_b)
        follow_req_list_url_a = reverse("follow-request-list", kwargs={"author_id": self.author_a.id})
        req_ba_resp = self.client.post(follow_req_list_url_a)
        self.assertEqual(req_ba_resp.status_code, 201)
        req_ba_id = FollowRequest.objects.get(actor=self.author_b, object=self.author_a).id

        # b) A accepts
        self.client.force_login(self.user_a)
        req_ba_accept_url = reverse("follow-request-accept", kwargs={"author_id": self.author_a.id, "id": req_ba_id})
        accept_ba_resp = self.client.post(req_ba_accept_url)
        self.assertEqual(accept_ba_resp.status_code, 200)

        # 6. Check visibility (B GETs A's post) -> NOW 200
        self.client.force_login(self.user_b)
        resp_mutual = self.client.get(entry_detail_url)
        self.assertEqual(resp_mutual.status_code, 200, "B should finally see the post after mutual approval.")
        self.assertEqual(resp_mutual.json().get("title"), "Mutual Friends Only")
