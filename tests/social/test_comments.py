from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from social.models import Author, Entry, EntryVisibility, EntryContentType, Comment, FollowRequest


class CommentApiTests(TestCase):
    """Tests for US #44 "As an author, I want to comment on entries that I can access, so I can make a witty reply." """
    def setUp(self):
        self.client = APIClient()

        # Entry owner
        self.owner_user = User.objects.create_user(username="owner", password="password")
        self.owner = Author.objects.get(user=self.owner_user)

        # Mutual friend
        self.friend_user = User.objects.create_user(username="friend", password="password")
        self.friend = Author.objects.get(user=self.friend_user)

        # Non-friend
        self.stranger_user = User.objects.create_user(username="stranger", password="password")
        self.stranger = Author.objects.get(user=self.stranger_user)

        # Public entry
        self.public_entry = Entry.objects.create(
            author=self.owner,
            serial="public-post",
            fqid=f"http://testserver/api/authors/{self.owner.id}/posts/public-post",
            title="Public post",
            content="Hello world",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        # Friends-only entry
        self.friends_entry = Entry.objects.create(
            author=self.owner,
            serial="friends-post",
            fqid=f"http://testserver/api/authors/{self.owner.id}/posts/friends-post",
            title="Friends post",
            content="Friends only content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
        )

        # Mutual follow between owner and friend
        FollowRequest.objects.create(
            fqid=f"http://testserver/api/authors/{self.owner.id}/followers/{self.friend.id}",
            actor=self.friend,
            object=self.owner,
            status=FollowRequest.Status.ACCEPTED,
            msg_summary="friend follows owner",
        )
        FollowRequest.objects.create(
            fqid=f"http://testserver/api/authors/{self.friend.id}/followers/{self.owner.id}",
            actor=self.owner,
            object=self.friend,
            status=FollowRequest.Status.ACCEPTED,
            msg_summary="owner follows friend",
        )

        # Deleted entry
        self.deleted_entry = Entry.objects.create(
            author=self.owner,
            serial="deleted-post",
            fqid=f"http://testserver/api/authors/{self.owner.id}/posts/deleted-post",
            title="Deleted post",
            content="This should not allow comments",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.DELETED,
        )

    def test_authenticated_author_can_comment_on_public_entry(self):
        # Friend user logs in and comments on a public post
        self.client.force_authenticate(user=self.friend_user)

        url = f"/api/authors/{self.owner.id}/posts/{self.public_entry.serial}/comments/"
        payload = {
            "content": "Nice public post!",
            "contentType": "text/plain",
        }

        response = self.client.post(url, payload, format="json")

        # Should successfully create a comment
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Comment.objects.count(), 1)

        # Double check the comment actually belongs to the right author and entry
        comment = Comment.objects.first()
        self.assertEqual(comment.author, self.friend)
        self.assertEqual(comment.entry, self.public_entry)
        self.assertEqual(comment.content, "Nice public post!")


    def test_mutual_friend_can_comment_on_friends_only_entry(self):
        # A mutual friend should be allowed to comment on a friends-only post
        self.client.force_authenticate(user=self.friend_user)

        url = f"/api/authors/{self.owner.id}/posts/{self.friends_entry.serial}/comments/"
        payload = {
            "content": "I can see this!",
            "contentType": "text/plain",
        }

        response = self.client.post(url, payload, format="json")

        self.assertEqual(response.status_code, 201)

        # Make sure the comment was actually saved in the DB
        self.assertTrue(
            Comment.objects.filter(
                entry=self.friends_entry,
                author=self.friend,
                content="I can see this!"
            ).exists()
        )


    def test_non_friend_cannot_comment_on_friends_only_entry(self):
        # Stranger tries to comment on a friends-only post
        self.client.force_authenticate(user=self.stranger_user)

        url = f"/api/authors/{self.owner.id}/posts/{self.friends_entry.serial}/comments/"
        payload = {
            "content": "Let me in",
            "contentType": "text/plain",
        }

        response = self.client.post(url, payload, format="json")

        # Should be blocked
        self.assertEqual(response.status_code, 403)

        # Also confirm the comment never got created
        self.assertFalse(
            Comment.objects.filter(
                entry=self.friends_entry,
                author=self.stranger,
                content="Let me in"
            ).exists()
        )


    def test_unauthenticated_user_cannot_comment(self):
        # No login -> should not be able to comment
        url = f"/api/authors/{self.owner.id}/posts/{self.public_entry.serial}/comments/"
        payload = {
            "content": "Anonymous comment",
            "contentType": "text/plain",
        }

        response = self.client.post(url, payload, format="json")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(Comment.objects.count(), 0)


    def test_owner_can_comment_on_own_friends_only_entry(self):
        # Post author should always be able to comment on their own entry
        self.client.force_authenticate(user=self.owner_user)

        url = f"/api/authors/{self.owner.id}/posts/{self.friends_entry.serial}/comments/"
        payload = {
            "content": "Talking to myself",
            "contentType": "text/plain",
        }

        response = self.client.post(url, payload, format="json")

        self.assertEqual(response.status_code, 201)

        # Confirm the comment exists
        self.assertTrue(
            Comment.objects.filter(
                entry=self.friends_entry,
                author=self.owner,
                content="Talking to myself"
            ).exists()
        )


    def test_non_friend_cannot_list_comments_on_friends_only_entry(self):
        # Create a comment first so there's something to try and read
        comment = Comment.objects.create(
            fqid="http://testserver/api/comments/1",
            author=self.owner,
            entry=self.friends_entry,
            content="Secret comment",
            content_type=EntryContentType.PLAIN,
        )

        # Stranger tries to view the comment list
        self.client.force_authenticate(user=self.stranger_user)

        url = f"/api/authors/{self.owner.id}/posts/{self.friends_entry.serial}/comments/"
        response = self.client.get(url)

        # Should not be allowed to see them
        self.assertEqual(response.status_code, 403)


    def test_mutual_friend_can_list_comments_on_friends_only_entry(self):
        # Create a comment visible to friends
        Comment.objects.create(
            fqid="http://testserver/api/comments/2",
            author=self.owner,
            entry=self.friends_entry,
            content="Friends can see this",
            content_type=EntryContentType.PLAIN,
        )

        # Friend should be able to retrieve the comment list
        self.client.force_authenticate(user=self.friend_user)

        url = f"/api/authors/{self.owner.id}/posts/{self.friends_entry.serial}/comments/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)


    def test_non_friend_cannot_retrieve_comment_on_friends_only_entry(self):
        # Create a comment
        comment = Comment.objects.create(
            fqid="http://testserver/api/comments/3",
            author=self.owner,
            entry=self.friends_entry,
            content="Hidden comment",
            content_type=EntryContentType.PLAIN,
        )

        # Stranger tries to fetch a single comment directly
        self.client.force_authenticate(user=self.stranger_user)

        url = f"/api/authors/{self.owner.id}/posts/{self.friends_entry.serial}/comments/{comment.id}/"
        response = self.client.get(url)

        # Should be blocked since they can't access the post
        self.assertEqual(response.status_code, 403)

    def test_authenticated_author_cannot_comment_on_deleted_entry(self):
        # Even an authenticated user should not be able to comment on a deleted entry
        self.client.force_authenticate(user=self.friend_user)

        url = f"/api/authors/{self.owner.id}/posts/{self.deleted_entry.serial}/comments/"
        payload = {
            "content": "This should fail",
            "contentType": "text/plain",
        }

        response = self.client.post(url, payload, format="json")

        # Deleted entries should reject new comments
        self.assertIn(response.status_code, [403, 404])

        # Confirm no comment was created
        self.assertFalse(
            Comment.objects.filter(
                entry=self.deleted_entry,
                author=self.friend,
                content="This should fail"
            ).exists()
        )