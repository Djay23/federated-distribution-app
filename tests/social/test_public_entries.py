from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from social.models import Author, Entry, EntryContentType, EntryVisibility


class PublicEntriesPageTests(TestCase):
    """
    Tests for the public entries browse page.
    This ensures authors can browse all public entries from everyone.
    """
    
    def setUp(self):
        # Create test users
        self.user1 = User.objects.create_user(username="user1", password="pass123")
        self.user2 = User.objects.create_user(username="user2", password="pass123")
        self.user3 = User.objects.create_user(username="user3", password="pass123")
        
        self.author1 = Author.objects.get(user=self.user1)
        self.author1.display_name = "Author One"
        self.author1.is_local = True
        self.author1.save()
        
        self.author2 = Author.objects.get(user=self.user2)
        self.author2.display_name = "Author Two"
        self.author2.is_local = True
        self.author2.save()
        
        self.author3 = Author.objects.get(user=self.user3)
        self.author3.display_name = "Author Three"
        self.author3.is_local = True
        self.author3.save()
        
        # Create public entries from different authors
        self.public_entry1 = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.author1.id}/posts/public-1",
            serial="public-1",
            author=self.author1,
            title="Public Post 1",
            content="This is a public post from author 1",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )
        
        self.public_entry2 = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.author2.id}/posts/public-2",
            serial="public-2",
            author=self.author2,
            title="Public Post 2",
            content="This is a public post from author 2",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )
        
        self.public_entry3 = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.author3.id}/posts/public-3",
            serial="public-3",
            author=self.author3,
            title="Public Post 3",
            content="This is a public post from author 3",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
        )
        
        # Create some non-public entries (should NOT appear on public page)
        self.friends_entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.author1.id}/posts/friends-1",
            serial="friends-1",
            author=self.author1,
            title="Friends Only Post",
            content="This is friends only",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.FRIENDS_ONLY,
        )
        
        self.unlisted_entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.author2.id}/posts/unlisted-1",
            serial="unlisted-1",
            author=self.author2,
            title="Unlisted Post",
            content="This is unlisted",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.UNLISTED,
        )
        
        self.deleted_entry = Entry.objects.create(
            fqid=f"http://localhost/api/authors/{self.author3.id}/posts/deleted-1",
            serial="deleted-1",
            author=self.author3,
            title="Deleted Post",
            content="This was deleted",
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.DELETED,
        )
    
    def test_unauthenticated_user_redirected_to_login(self):
        """Unauthenticated users should be redirected to login page."""
        response = self.client.get(reverse("public-entries-page"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
    
    def test_authenticated_user_can_access_public_entries_page(self):
        """Authenticated users should be able to access the public entries page."""
        self.client.force_login(self.user1)
        response = self.client.get(reverse("public-entries-page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Browse Public Entries")
    
    def test_page_shows_all_public_entries(self):
        """The page should display all public entries from all authors."""
        self.client.force_login(self.user1)
        response = self.client.get(reverse("public-entries-page"))
        
        # Check that all 3 public posts are shown
        self.assertContains(response, "Public Post 1")
        self.assertContains(response, "Public Post 2")
        self.assertContains(response, "Public Post 3")
        self.assertContains(response, "Author One")
        self.assertContains(response, "Author Two")
        self.assertContains(response, "Author Three")
    
    def test_page_does_not_show_non_public_entries(self):
        """The page should NOT display friends-only, unlisted, or deleted entries."""
        self.client.force_login(self.user1)
        response = self.client.get(reverse("public-entries-page"))
        
        # Check that non-public posts are NOT shown
        self.assertNotContains(response, "Friends Only Post")
        self.assertNotContains(response, "Unlisted Post")
        self.assertNotContains(response, "Deleted Post")
    
    def test_entries_ordered_by_most_recent(self):
        """Entries should be ordered by published_at in descending order."""
        self.client.force_login(self.user1)
        response = self.client.get(reverse("public-entries-page"))
        
        # Get the entries from the response context
        entries = response.context["entries"]
        
        # Check that entries are ordered by most recent first
        self.assertEqual(len(entries), 3)
        # The most recent entry should be first (they're created in order, so entry3 is newest)
        self.assertEqual(entries[0].serial, "public-3")
        self.assertEqual(entries[1].serial, "public-2")
        self.assertEqual(entries[2].serial, "public-1")
    
    def test_page_includes_link_to_stream(self):
        """The page should include a link back to the user's stream."""
        self.client.force_login(self.user1)
        response = self.client.get(reverse("public-entries-page"))
        
        self.assertContains(response, "Back to Your Stream")
        self.assertContains(response, reverse("stream-page"))
    
    def test_empty_state_when_no_public_entries(self):
        """If there are no public entries, show appropriate message."""
        # Delete all public entries
        Entry.objects.filter(visibility=EntryVisibility.PUBLIC).delete()
        
        self.client.force_login(self.user1)
        response = self.client.get(reverse("public-entries-page"))
        
        self.assertContains(response, "No public entries available yet")
    
    def test_current_author_passed_to_template(self):
        """The current author should be passed to the template context."""
        self.client.force_login(self.user1)
        response = self.client.get(reverse("public-entries-page"))
        
        self.assertIn("current_author", response.context)
        self.assertEqual(response.context["current_author"].id, self.author1.id)
