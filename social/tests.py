from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Author, Entry, EntryContentType, EntryVisibility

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
