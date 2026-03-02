from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework.test import APITestCase

from social.models import Author, FollowRequest, Entry, EntryVisibility

class UnfollowHidesEntriesTests(APITestCase):
    """
    Tests for User Story: "As an author, I want to unfollow authors I am following,
    so that I don't have to see their entries anymore."
    """

    def setUp(self):
        """Create 3 local authors with Users: A, B, C."""
        self.user_a = User.objects.create_user(username="author_to_follow", password="password123")
        self.author_a = Author.objects.get(user=self.user_a)
        self.author_a.display_name = "Follower A"
        self.author_a.is_local = True
        self.author_a.save()

        self.user_b = User.objects.create_user(username="author_to_post", password="password123")
        self.author_b = Author.objects.get(user=self.user_b)
        self.author_b.display_name = "Poster B"
        self.author_b.is_local = True
        self.author_b.save()

        self.user_c = User.objects.create_user(username="another_user", password="password123")
        self.author_c = Author.objects.get(user=self.user_c)
        self.author_c.display_name = "Stranger C"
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

    def test_unfollow_removes_followed_authors_entries_from_stream(self):
        """Verify following brings the post into the stream, and unfollowing removes it."""
        # 1. B creates a PUBLIC post
        self.client.force_login(self.user_b)
        entry_list_url = reverse("entry-list", kwargs={"author_id": self.author_b.id})
        post_data = {
            "title": "Unlisted Stream Post",
            "content": "You can only see me if you follow me!",
            "contentType": "text/plain",
            "visibility": EntryVisibility.UNLISTED
        }
        create_resp = self.client.post(entry_list_url, post_data, format="json")
        self.assertEqual(create_resp.status_code, 201)

        # 2. A follows B
        self._create_accepted_follow(self.author_a, self.author_b)

        # 3. As A, check the stream
        self.client.force_login(self.user_a)
        stream_url = reverse("stream-page")
        
        stream_resp_following = self.client.get(stream_url)
        self.assertEqual(stream_resp_following.status_code, 200)
        self.assertContains(
            stream_resp_following, 
            "Unlisted Stream Post", 
            msg_prefix="A should see B's unlisted post in their stream since A follows B."
        )

        # 4. As A, unfollow B via the following detail API endpoint
        unfollow_url = reverse("following-detail", kwargs={
            "author_id": self.author_a.id,
            "following_fqid": self.author_b.fqid
        })
        unfollow_resp = self.client.delete(unfollow_url)
        self.assertEqual(unfollow_resp.status_code, 204)

        # 5. As A, check the stream again
        stream_resp_unfollowed = self.client.get(stream_url)
        self.assertEqual(stream_resp_unfollowed.status_code, 200)
        self.assertNotContains(
            stream_resp_unfollowed, 
            "Unlisted Stream Post", 
            msg_prefix="A should no longer see B's unlisted post in their stream after unfollowing."
        )

    def test_unfollow_when_not_following_is_handled(self):
        """Verify trying to unfollow an author you don't follow returns exactly 404 NOT FOUND from API."""
        self.client.force_login(self.user_a)
        
        # A attempts to unfollow B, but A is not following B
        unfollow_url = reverse("following-detail", kwargs={
            "author_id": self.author_a.id,
            "following_fqid": self.author_b.fqid
        })
        unfollow_resp = self.client.delete(unfollow_url)
        
        # FollowingViewSet.destroy returns 404 if the FollowRequest does not exist
        self.assertEqual(unfollow_resp.status_code, 404)
        
    def test_cannot_unfollow_on_behalf_of_another_author(self):
        """Verify another logged-in user cannot execute a DELETE on A's follow of B."""
        # A follows B
        self._create_accepted_follow(self.author_a, self.author_b)
        
        # Login as C
        self.client.force_login(self.user_c)

        # C tries to send DELETE on A's behalf
        unfollow_url = reverse("following-detail", kwargs={
            "author_id": self.author_a.id,
            "following_fqid": self.author_b.fqid
        })
        unfollow_resp = self.client.delete(unfollow_url)
        
        # FollowingViewSet.destroy checks author.user_id != request.user.id
        self.assertEqual(unfollow_resp.status_code, 403)
        
        # Verify the follow still exists
        self.assertTrue(FollowRequest.objects.filter(actor=self.author_a, object=self.author_b).exists())
