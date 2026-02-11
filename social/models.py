from django.db import models
from django.utils import timezone


class EntryVisibility(models.TextChoices):
    PUBLIC = "PUBLIC", "Public"
    UNLISTED = "UNLISTED", "Unlisted"
    FRIENDS_ONLY = "FRIENDS_ONLY", "Friends-only"
    DELETED = "DELETED", "Deleted"


class EntryContentType(models.TextChoices):
    PLAIN = "text/plain", "Plain text"
    MARKDOWN = "text/markdown", "CommonMark"
    IMAGE_JPEG = "image/jpeg", "JPEG"
    IMAGE_PNG = "image/png", "PNG"


# Create your models here.
class Author(models.Model):
    '''
    Docstring for Author
    
    :var TODO: Description
    :var note: Description
    :vartype note: on
    '''
    pass


class Entry(models.Model):
    """
    A post/entry. Stable URL (fqid) should not change across edits.
    Deletion is soft: set visibility=DELETED and deleted_at.
    """

    # Core identity
    fqid = models.URLField(max_length=512, unique=True)
    serial = models.CharField(
        max_length=255,
        help_text="URL-safe identifier segment (no scheme, no colon). Unique per author."
    )

    author = models.ForeignKey(
        "Author", 
        on_delete=models.CASCADE,
        related_name="entries",
    )

    title = models.CharField(max_length=255, blank=True)
    content = models.TextField(blank=True)
    content_type = models.CharField(
        max_length=50,
        choices=EntryContentType.choices,
        default=EntryContentType.PLAIN,
    )

    # Visibility purposes for future
    visibility = models.CharField(
        max_length=20,
        choices=EntryVisibility.choices,
        default=EntryVisibility.PUBLIC,
        db_index=True,
    )
    published_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    # Federation-ready fields (uncomment for Part 3+)
    # is_local = models.BooleanField(default=True, db_index=True)
    # source_node = models.ForeignKey(
    #     "Node",
    #     null=True,
    #     blank=True,
    #     on_delete=models.SET_NULL,
    #     related_name="received_entries",
    #     help_text="If received from remote, which node sent it.",
    # )
    # origin_fqid = models.URLField(
    #     max_length=512,
    #     blank=True,
    #     help_text="Original/canonical fqid if stored as a local copy.",
    # )
    class Meta:
        """
        Putting this here in-case I forget:

        Constraints and indexes for Entry model.
            - Unique constraint on (author, serial) to ensure each author has unique serials.
            - Index on (visibility, published_at desc) for efficient feed queries by visibility and recency.
            - Index on (author, published_at desc) for efficient retrieval of an author's entries in reverse chronological order.
        """
        constraints = [
            models.UniqueConstraint(fields=["author", "serial"], name="uniq_entry_serial_per_author"),
        ]
        indexes = [
            models.Index(fields=["visibility", "-published_at"], name="idx_entry_vis_pubdesc"),
            models.Index(fields=["author", "-published_at"], name="idx_entry_author_pubdesc"),
        ]

    def soft_delete(self):
        """
        Marks this entry as deleted while keeping the row in DB.

        Thought it may be helpful in the future for auditing, undelete, or federation purposes. Also avoids the complexity of cascading deletes for now.
        """
        self.visibility = EntryVisibility.DELETED
        self.deleted_at = timezone.now()
        self.save(update_fields=["visibility", "deleted_at", "updated_at"])

    def __str__(self) -> str:
        return f"Entry({self.fqid})"


class EntryLike(models.Model):
    """
    A like on an entry. For local-only MVP though, this is enough for now.
    For federation later, keep fqid so we can dedupe incoming likes.

    fqid - Only purpose is to identify duplicates across federation. Deduplications essentially.
    """

    fqid = models.URLField(max_length=512, unique=True)
    entry = models.ForeignKey(
        Entry,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    author = models.ForeignKey(
        "Author",
        on_delete=models.CASCADE,
        related_name="entry_likes",
    )

    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    # Federation-ready (uncomment for Part 3+)
    # is_local = models.BooleanField(default=True, db_index=True)
    # source_node = models.ForeignKey(
    #     "Node",
    #     null=True,
    #     blank=True,
    #     on_delete=models.SET_NULL,
    #     related_name="received_entry_likes",
    # )

    class Meta:
        """
        (Same as Entry entity)

        Constraints for EntryLike model:
            - Unique constraint on (entry, author) to ensure an author can only like an entry once.
            - Index on (entry, created_at) for efficient retrieval of likes for an entry in chronological order.
            - Index on (author, created_at) for efficient retrieval of likes by an author in chronological order.
        """
        constraints = [
            models.UniqueConstraint(fields=["entry", "author"], name="uniq_like_per_author_per_entry"),
        ]
        indexes = [
            models.Index(fields=["entry", "created_at"], name="idx_like_entry_time"),
            models.Index(fields=["author", "created_at"], name="idx_like_author_time"),
        ]

    def __str__(self) -> str:
        return f"EntryLike(entry={self.entry_id}, author={self.author_id})"


class Comment(models.Model):
    '''
    TODO: fill in author and entry once andy and oreva are done 
    note: on delete cascade
    '''
    id = models.BigAutoField(primary_key=True)
    author = models.ForeignKey("Author", on_delete=models.CASCADE) 
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE)
    content = models.TextField()
    content_type = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False)

    def __str__(self):
        return f'Comment made by {self.author} on Entry {self.entry_id}'


class Likes(models.Model):
    '''
    TODO: 
    Docstring for Likes
    '''
    pass


# class Node(models.Model):
#     """
#     Placeholder for Node model (federation, Part 3+).
#     TODO: Implement fully when needed.
#     """
#     pass
