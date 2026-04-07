import uuid

from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
from django.conf import settings

class EntryVisibility(models.TextChoices):
    PUBLIC = "PUBLIC", "Public"
    UNLISTED = "UNLISTED", "Unlisted"
    FRIENDS_ONLY = "FRIENDS_ONLY", "friends only"
    DELETED = "DELETED", "Deleted"


class EntryContentType(models.TextChoices):
    PLAIN = "text/plain", "Plain text"
    MARKDOWN = "text/markdown", "CommonMark"
    IMAGE_JPEG = "image/jpeg", "JPEG"
    IMAGE_PNG = "image/png", "PNG"

# Create your models here.
class Author(models.Model):
    """
    Federated identity for a person who can create Entries, Comments, Likes.

    Key ideas:
    - Internal PK is UUID (easy + avoids circular URL issues).
    - Federated identity is `fqid` (full API URL). Your API serializer should output this as "id".
    - Local authors: is_local=True and user is set.
    - Remote authors: is_local=False and user is NULL.
    """

    # Internal identity (DB)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Federated identity + routing
    fqid = models.URLField(max_length=512, unique=True, blank=True, null=True)  
    host = models.URLField(max_length=512, db_index=True, blank=True)

    # Profile fields
    display_name = models.CharField(max_length=255, default="")
    description = models.TextField(blank=True, default="")
    github = models.URLField(blank=True)
    profile_image = models.URLField(blank=True)
    web = models.URLField(max_length=512, blank=True)

    # Critical field for fast logic/queries
    is_local = models.BooleanField(default=True, db_index=True)

    #track when we last used 
    last_github_sync = models.DateTimeField(null=True, blank=True)

    # Only local authors have a Django auth account
    user = models.OneToOneField(
        User,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="author_profile",
    )

    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["is_local", "host"], name="idx_author_local_host"),
            models.Index(fields=["host", "display_name"], name="idx_author_host_name"),
        ]

    def save(self, *args, **kwargs):
        """
        For local authors, auto-fill fqid/host/web if missing.
        Uses a direct DB update after first save to avoid recursion issues.
        """
        super().save(*args, **kwargs)

        if not self.is_local:
            return

        base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
        if not base:
            # If BASE_URL isn't set, don't guess—leave fields as-is.
            return

        api_host = f"{base}/api/"
        author_api = f"{api_host}authors/{self.id}"
        author_web = f"{base}/authors/{self.id}"

        updates = {}
        if not self.host:
            updates["host"] = api_host
        if not self.fqid:
            updates["fqid"] = author_api
        if not self.web:
            updates["web"] = author_web

        if updates:
            Author.objects.filter(pk=self.pk).update(**updates)
            # Keep the in-memory instance consistent too
            for k, v in updates.items():
                setattr(self, k, v)

    def is_remote(self) -> bool:
        return not self.is_local

    @property
    def safe_profile_image(self) -> str:
        from django.urls import reverse
        if not self.profile_image:
            return ""
        if self.is_local:
            return self.profile_image
        return reverse('proxy-author-profile-image', kwargs={'author_id': self.id})

    def __str__(self) -> str:
        return f"Author({self.display_name})"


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

    #field for github events this prevents duplicate entries when they are pulled from githib
    github_event_id = models.CharField(max_length=255, blank=True, null=True, unique=True)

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
    # stored via HostedImage upload.. I hate this too LOL
    image = models.URLField(max_length=512, blank=True, default="")

    published_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    # Federation-ready fields (uncomment for Part 3+)
    is_local = models.BooleanField(default=True, db_index=True)
    source_node = models.ForeignKey(
        "Node",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="received_entries",
        help_text="If received from remote, which node sent it.",
    )
    origin_fqid = models.URLField(
        max_length=512,
        blank=True,
        help_text="Original/canonical fqid if stored as a local copy.",
    )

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
    is_local = models.BooleanField(default=True, db_index=True)
    source_node = models.ForeignKey(
        "Node",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="received_entry_likes",
    )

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
    """
    A comment on an entry. Can be nested (reply to another comment).
    For federation, fqid provides stable identity across nodes.
    """
    id = models.BigAutoField(primary_key=True)
    fqid = models.URLField(max_length=512, unique=True, blank=True)
    
    author = models.ForeignKey("Author", on_delete=models.CASCADE, related_name="comments")
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="comments")
    
    content = models.TextField()
    content_type = models.CharField(max_length=50, choices=EntryContentType.choices, default=EntryContentType.PLAIN)
    
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    
    is_deleted = models.BooleanField(default=False, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["entry", "created_at"], name="idx_comment_entry_time"),
            models.Index(fields=["author", "created_at"], name="idx_comment_author_time"),
            models.Index(fields=["entry", "is_deleted", "created_at"], name="idx_comment_entry_active"),
        ]

    def soft_delete(self):
        """
        Marks this comment as deleted while keeping the row in DB.
        """
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save(update_fields=["is_deleted", "deleted_at", "updated_at"])

    def __str__(self):
        return f'Comment by {self.author.display_name} on Entry {self.entry_id}'

class CommentLike(models.Model):
    """
    A like on a comment.
    """
    fqid = models.URLField(max_length=512, unique=True)
    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    author = models.ForeignKey(
        "Author",
        on_delete=models.CASCADE,
        related_name="comment_likes",
    )
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["comment", "author"], name="uniq_comment_like_per_author"),
        ]
        indexes = [
            models.Index(fields=["comment", "created_at"], name="idx_commentlike_comment_time"),
            models.Index(fields=["author", "created_at"], name="idx_commentlike_author_time"),
        ]

    def __str__(self) -> str:
        return f"CommentLike(comment={self.comment_id}, author={self.author_id})"


class Likes(models.Model):
    '''
    TODO: 
    Docstring for Likes
    '''
    pass

class FollowRequest(models.Model):
    """
    Handles the sending of follow requests from actor to object. Stores request status
    actor: author sending request
    object: author receiving request
    status: saves as PENDING, ACCEPTED, REJECTED
    """
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    fqid = models.URLField(max_length=512, unique=True, blank=True)

    #Author sending follow request
    actor = models.ForeignKey(
        "Author", 
        on_delete=models.CASCADE,
        related_name="sent_follow_requests",
    )
    #Indiviudal receiving follow request
    object = models.ForeignKey(
        "Author",
        on_delete=models.CASCADE,
        related_name="receive_follow_requests",
    )
    #Msg summary for user: Alice sent a follow request to Bob
    msg_summary = models.CharField(max_length=500, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True
    )
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        constraints = [
            #Ensure that an actor can only send one follow request to an object
            models.UniqueConstraint(
                fields=["actor", "object"],
                name="unique_follow_request_sender_receiver"
            ),
        ]
        #Lookup table for pending requests for object and sent requests by actor
        indexes = [
            models.Index(fields=["object", "status"], name="idx_follow_req_obj_status"),
            models.Index(fields=["actor", "status"], name="idx_follow_req_actor_status"),
        ]

    def __str__(self) -> str:
        return f"FollowRequest({self.actor} sent to {self.object}, {self.status})"


class HostedImage(models.Model):
    """
    Image hosted on this node, used in CommonMark entries.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    uploader = models.ForeignKey(
        "Author",
        on_delete=models.CASCADE,
        related_name="hosted_images",
    )
    file = models.ImageField(upload_to="uploads/images/")
    content_type = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["uploader", "-created_at"], name="idx_hostedimage_uploader_time"),
        ]

    def __str__(self) -> str:
        return f"HostedImage({self.id}, uploader={self.uploader_id})"


class Node(models.Model):
    """
    MODIFY IF NEEDED
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    host = models.URLField(max_length=512, unique=True)
    api_base = models.URLField(max_length=512, unique=True)
    display_name = models.CharField(max_length=255, blank=True)

    is_active = models.BooleanField(default=True, db_index=True)
    is_approved = models.BooleanField(default=False, db_index=True)

    outbound_username = models.CharField(max_length=255, blank=True)
    outbound_password = models.CharField(max_length=255, blank=True)
    inbound_username = models.CharField(max_length=255, blank=True)
    inbound_password = models.CharField(max_length=255, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["is_active", "is_approved"], name="idx_node_active_approved"),
        ]
