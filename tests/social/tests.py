from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status

from .models import Author, Entry, EntryContentType, EntryVisibility, FollowRequest

#tests are generated from chatgpt
class AuthorPostEditPageTests(TestCase):
	'''
	tests author edit page flow
	'''
	def setUp(self):
		self.owner_user = User.objects.create_user(username="owner", password="pass123")
		self.other_user = User.objects.create_user(username="other", password="pass123")

		self.owner_author = Author.objects.create(
			user=self.owner_user,
			display_name="Owner",
			is_local=True,
		)
		self.other_author = Author.objects.create(
			user=self.other_user,
			display_name="Other",
			is_local=True,
		)

		self.entry = Entry.objects.create(
			fqid=f"https://example.com/api/authors/{self.owner_author.id}/posts/entry-1",
			serial="entry-1",
			author=self.owner_author,
			title="Original title",
			content="Original content",
			content_type=EntryContentType.PLAIN,
			visibility=EntryVisibility.PUBLIC,
		)

	def test_owner_can_view_edit_page(self):
		self.client.force_login(self.owner_user)

		response = self.client.get(
			reverse(
				"public-author-post-edit-page",
				kwargs={"author_id": self.owner_author.id, "serial": self.entry.serial},
			)
		)

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "Edit Post")

	def test_non_owner_cannot_edit_page(self):
		self.client.force_login(self.other_user)

		response = self.client.get(
			reverse(
				"public-author-post-edit-page",
				kwargs={"author_id": self.owner_author.id, "serial": self.entry.serial},
			)
		)

		self.assertEqual(response.status_code, 403)

	def test_owner_can_update_entry(self):
		self.client.force_login(self.owner_user)

		response = self.client.post(
			reverse(
				"public-author-post-edit-page",
				kwargs={"author_id": self.owner_author.id, "serial": self.entry.serial},
			),
			{
				"title": "Updated title",
				"content": "Fixed typo",
				"content_type": EntryContentType.PLAIN,
				"visibility": EntryVisibility.PUBLIC,
			},
		)

		self.assertRedirects(
			response,
			reverse("public-author-profile-page", kwargs={"author_id": self.owner_author.id}),
		)

		self.entry.refresh_from_db()
		self.assertEqual(self.entry.title, "Updated title")
		self.assertEqual(self.entry.content, "Fixed typo")


class EntryViewSetAPITests(APITestCase):
    def setUp(self):
        self.owner_user = User.objects.create_user(username="owner", password="pass123")
        self.other_user = User.objects.create_user(username="other", password="pass123")

        self.owner_author = Author.objects.create(
            user=self.owner_user,
            display_name="Owner",
            is_local=True,
        )
        self.other_author = Author.objects.create(
            user=self.other_user,
            display_name="Other",
            is_local=True,
        )

        self.public_entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.owner_author.id}/posts/public-1",
            serial="public-1",
            author=self.owner_author,
            title="Public Post",
            content="Public content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

        self.friends_entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.owner_author.id}/posts/friends-1",
            serial="friends-1",
            author=self.owner_author,
            title="Friends Only Post",
            content="Secret content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
        )

    def test_list_entries_unauthenticated_sees_only_public(self):
        url = f"/api/authors/{self.owner_author.id}/posts/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title"], "Public Post")

    def test_list_entries_owner_sees_all(self):
        self.client.force_login(self.owner_user)
        url = f"/api/authors/{self.owner_author.id}/posts/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_create_entry_unauthenticated_fails(self):
        url = f"/api/authors/{self.owner_author.id}/posts/"
        response = self.client.post(url, {
            "title": "New Post",
            "content": "Content",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        })

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_create_entry_wrong_user_fails(self):
        self.client.force_login(self.other_user)
        url = f"/api/authors/{self.owner_author.id}/posts/"
        response = self.client.post(url, {
            "title": "New Post",
            "content": "Content",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        })

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_create_entry_owner_succeeds(self):
        self.client.force_login(self.owner_user)
        url = f"/api/authors/{self.owner_author.id}/posts/"
        response = self.client.post(url, {
            "title": "New Post",
            "content": "My new content",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        })

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["title"], "New Post")
        self.assertEqual(response.data["type"], "post")
        self.assertIn("id", response.data)

    def test_retrieve_public_entry_unauthenticated(self):
        url = f"/api/authors/{self.owner_author.id}/posts/{self.public_entry.serial}/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Public Post")

    def test_retrieve_friends_only_entry_non_friend_fails(self):
        url = f"/api/authors/{self.owner_author.id}/posts/{self.friends_entry.serial}/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_retrieve_friends_only_entry_owner_succeeds(self):
        self.client.force_login(self.owner_user)
        url = f"/api/authors/{self.owner_author.id}/posts/{self.friends_entry.serial}/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Friends Only Post")

    def test_retrieve_friends_only_entry_friend_succeeds(self):
        FollowRequest.objects.create(
            fqid="http://localhost/fr/1",
            actor=self.other_author,
            object=self.owner_author,
            status=FollowRequest.Status.ACCEPTED,
        )
        FollowRequest.objects.create(
            fqid="http://localhost/fr/2",
            actor=self.owner_author,
            object=self.other_author,
            status=FollowRequest.Status.ACCEPTED,
        )

        self.client.force_login(self.other_user)
        url = f"/api/authors/{self.owner_author.id}/posts/{self.friends_entry.serial}/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Friends Only Post")

    def test_update_entry_owner_succeeds(self):
        self.client.force_login(self.owner_user)
        url = f"/api/authors/{self.owner_author.id}/posts/{self.public_entry.serial}/"
        response = self.client.put(url, {
            "title": "Updated Title",
            "content": "Updated content",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Updated Title")

    def test_update_entry_non_owner_fails(self):
        self.client.force_login(self.other_user)
        url = f"/api/authors/{self.owner_author.id}/posts/{self.public_entry.serial}/"
        response = self.client.put(url, {
            "title": "Hacked Title",
            "content": "Hacked",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_delete_entry_owner_soft_deletes(self):
        self.client.force_login(self.owner_user)
        url = f"/api/authors/{self.owner_author.id}/posts/{self.public_entry.serial}/"
        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.public_entry.refresh_from_db()
        self.assertEqual(self.public_entry.visibility, EntryVisibility.DELETED)
        self.assertIsNotNone(self.public_entry.deleted_at)

    def test_retrieve_deleted_entry_returns_404(self):
        self.public_entry.soft_delete()

        url = f"/api/authors/{self.owner_author.id}/posts/{self.public_entry.serial}/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class CommentViewSetAPITests(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username="user1", password="pass123")
        self.user2 = User.objects.create_user(username="user2", password="pass123")

        self.author1 = Author.objects.create(
            user=self.user1,
            display_name="Author 1",
            is_local=True,
        )
        self.author2 = Author.objects.create(
            user=self.user2,
            display_name="Author 2",
            is_local=True,
        )

        self.entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.author1.id}/posts/entry-1",
            serial="entry-1",
            author=self.author1,
            title="Test Entry",
            content="Test content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

    def test_list_comments(self):
        from .models import Comment
        Comment.objects.create(
            fqid="http://localhost/c1",
            author=self.author2,
            entry=self.entry,
            content="Great post!",
            content_type=EntryContentType.PLAIN,
        )

        url = f"/api/authors/{self.author1.id}/posts/{self.entry.serial}/comments/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["type"], "comments")
        self.assertEqual(response.data["count"], 1)

    def test_create_comment_authenticated(self):
        self.client.force_login(self.user2)
        url = f"/api/authors/{self.author1.id}/posts/{self.entry.serial}/comments/"
        response = self.client.post(url, {
            "content": "Nice post!",
            "contentType": "text/plain",
        })

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["content"], "Nice post!")
        self.assertEqual(response.data["type"], "comment")

    def test_create_comment_unauthenticated_fails(self):
        url = f"/api/authors/{self.author1.id}/posts/{self.entry.serial}/comments/"
        response = self.client.post(url, {
            "content": "Nice post!",
            "contentType": "text/plain",
        })

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_update_comment_owner_succeeds(self):
        from .models import Comment
        comment = Comment.objects.create(
            fqid="http://localhost/c1",
            author=self.author2,
            entry=self.entry,
            content="Original comment",
            content_type=EntryContentType.PLAIN,
        )

        self.client.force_login(self.user2)
        url = f"/api/authors/{self.author1.id}/posts/{self.entry.serial}/comments/{comment.pk}/"
        response = self.client.put(url, {
            "content": "Updated comment",
            "contentType": "text/plain",
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["content"], "Updated comment")

    def test_delete_comment_owner_soft_deletes(self):
        from .models import Comment
        comment = Comment.objects.create(
            fqid="http://localhost/c1",
            author=self.author2,
            entry=self.entry,
            content="To be deleted",
            content_type=EntryContentType.PLAIN,
        )

        self.client.force_login(self.user2)
        url = f"/api/authors/{self.author1.id}/posts/{self.entry.serial}/comments/{comment.pk}/"
        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        comment.refresh_from_db()
        self.assertTrue(comment.is_deleted)


class EntryLikeViewSetAPITests(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username="user1", password="pass123")
        self.user2 = User.objects.create_user(username="user2", password="pass123")

        self.author1 = Author.objects.create(
            user=self.user1,
            display_name="Author 1",
            is_local=True,
        )
        self.author2 = Author.objects.create(
            user=self.user2,
            display_name="Author 2",
            is_local=True,
        )

        self.entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.author1.id}/posts/entry-1",
            serial="entry-1",
            author=self.author1,
            title="Test Entry",
            content="Test content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

    def test_list_likes(self):
        from .models import EntryLike
        EntryLike.objects.create(
            fqid="http://localhost/like1",
            entry=self.entry,
            author=self.author2,
        )

        url = f"/api/authors/{self.author1.id}/posts/{self.entry.serial}/likes/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["type"], "likes")
        self.assertEqual(response.data["count"], 1)

    def test_create_like_authenticated(self):
        self.client.force_login(self.user2)
        url = f"/api/authors/{self.author1.id}/posts/{self.entry.serial}/likes/"
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["type"], "like")

    def test_create_like_unauthenticated_fails(self):
        url = f"/api/authors/{self.author1.id}/posts/{self.entry.serial}/likes/"
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_duplicate_like_fails(self):
        from .models import EntryLike
        EntryLike.objects.create(
            fqid="http://localhost/like1",
            entry=self.entry,
            author=self.author2,
        )

        self.client.force_login(self.user2)
        url = f"/api/authors/{self.author1.id}/posts/{self.entry.serial}/likes/"
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_like(self):
        from .models import EntryLike
        like = EntryLike.objects.create(
            fqid="http://localhost/like1",
            entry=self.entry,
            author=self.author2,
        )

        self.client.force_login(self.user2)
        url = f"/api/authors/{self.author1.id}/posts/{self.entry.serial}/likes/"
        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(EntryLike.objects.filter(pk=like.pk).exists())


class FollowRequestViewSetAPITests(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username="user1", password="pass123")
        self.user2 = User.objects.create_user(username="user2", password="pass123")

        self.author1 = Author.objects.create(
            user=self.user1,
            display_name="Author 1",
            is_local=True,
        )
        self.author2 = Author.objects.create(
            user=self.user2,
            display_name="Author 2",
            is_local=True,
        )

    def test_create_follow_request(self):
        self.client.force_login(self.user1)
        url = f"/api/authors/{self.author2.id}/follow_requests/"
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["type"], "Follow")
        self.assertEqual(response.data["status"], "PENDING")

    def test_create_follow_request_unauthenticated_fails(self):
        url = f"/api/authors/{self.author2.id}/follow_requests/"
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_cannot_follow_yourself(self):
        self.client.force_login(self.user1)
        url = f"/api/authors/{self.author1.id}/follow_requests/"
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_follow_requests_for_author(self):
        FollowRequest.objects.create(
            fqid="http://localhost/fr1",
            actor=self.author1,
            object=self.author2,
            status=FollowRequest.Status.PENDING,
        )

        self.client.force_login(self.user2)
        url = f"/api/authors/{self.author2.id}/follow_requests/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_accept_follow_request(self):
        fr = FollowRequest.objects.create(
            fqid="http://localhost/fr1",
            actor=self.author1,
            object=self.author2,
            status=FollowRequest.Status.PENDING,
        )

        self.client.force_login(self.user2)
        url = f"/api/authors/{self.author2.id}/follow_requests/{fr.id}/accept/"
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        fr.refresh_from_db()
        self.assertEqual(fr.status, FollowRequest.Status.ACCEPTED)

    def test_reject_follow_request(self):
        fr = FollowRequest.objects.create(
            fqid="http://localhost/fr1",
            actor=self.author1,
            object=self.author2,
            status=FollowRequest.Status.PENDING,
        )

        self.client.force_login(self.user2)
        url = f"/api/authors/{self.author2.id}/follow_requests/{fr.id}/reject/"
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        fr.refresh_from_db()
        self.assertEqual(fr.status, FollowRequest.Status.REJECTED)

    def test_only_recipient_can_accept(self):
        fr = FollowRequest.objects.create(
            fqid="http://localhost/fr1",
            actor=self.author1,
            object=self.author2,
            status=FollowRequest.Status.PENDING,
        )

        self.client.force_login(self.user1)
        url = f"/api/authors/{self.author2.id}/follow_requests/{fr.id}/accept/"
        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class FollowersViewSetAPITests(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username="user1", password="pass123")
        self.user2 = User.objects.create_user(username="user2", password="pass123")

        self.author1 = Author.objects.create(
            user=self.user1,
            display_name="Author 1",
            is_local=True,
        )
        self.author2 = Author.objects.create(
            user=self.user2,
            display_name="Author 2",
            is_local=True,
        )

    def test_list_followers(self):
        FollowRequest.objects.create(
            fqid="http://localhost/fr1",
            actor=self.author1,
            object=self.author2,
            status=FollowRequest.Status.ACCEPTED,
        )

        url = f"/api/authors/{self.author2.id}/followers/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["type"], "followers")
        self.assertEqual(len(response.data["followers"]), 1)

    def test_check_if_follower_exists(self):
        FollowRequest.objects.create(
            fqid="http://localhost/fr1",
            actor=self.author1,
            object=self.author2,
            status=FollowRequest.Status.ACCEPTED,
        )

        url = f"/api/authors/{self.author2.id}/followers/{self.author1.id}/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["type"], "author")

    def test_check_non_follower_returns_404(self):
        url = f"/api/authors/{self.author2.id}/followers/{self.author1.id}/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_remove_follower(self):
        FollowRequest.objects.create(
            fqid="http://localhost/fr1",
            actor=self.author1,
            object=self.author2,
            status=FollowRequest.Status.ACCEPTED,
        )

        self.client.force_login(self.user2)
        url = f"/api/authors/{self.author2.id}/followers/{self.author1.id}/"
        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(FollowRequest.objects.filter(
            actor=self.author1,
            object=self.author2
        ).exists())


class LikedViewSetAPITests(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username="user1", password="pass123")
        self.author1 = Author.objects.create(
            user=self.user1,
            display_name="Author 1",
            is_local=True,
        )

        self.entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.author1.id}/posts/entry-1",
            serial="entry-1",
            author=self.author1,
            title="Test Entry",
            content="Test content",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )

    def test_list_liked_entries_by_author(self):
        from .models import EntryLike
        EntryLike.objects.create(
            fqid="http://localhost/like1",
            entry=self.entry,
            author=self.author1,
        )

        url = f"/api/authors/{self.author1.id}/liked/"
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["type"], "likes")
        self.assertEqual(response.data["count"], 1)
