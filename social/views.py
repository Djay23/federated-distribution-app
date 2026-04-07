import re
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.authentication import SessionAuthentication
from social.authentication import NodeAuthentication
from django.contrib import messages

from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, JsonResponse
from django.views.decorators.http import require_POST
from django.urls import reverse
from django.conf import settings
from django.db.models import Q, Count
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.http import Http404
from urllib.parse import unquote
from .github_activity import import_github_activity_for_author
from datetime import timedelta
import uuid
import base64

from .models import Author, Entry, EntryLike, Comment, CommentLike, FollowRequest, EntryVisibility, HostedImage, EntryContentType, Node
from .forms import AuthorProfileForm, EntryCreateForm, NodeForm, ImageUploadForm
from .federation import (
    deliver_entry_to_remote_followers,
    get_or_create_remote_author,
    send_follow_to_remote_author,
    send_unfollow_to_remote_author,
    send_accept_to_remote_author,
    send_reject_to_remote_author,
    send_unfollow_to_remote_author,
    sync_pending_outbound_follows,
    send_like_to_remote_author,
    send_unlike_to_remote_author,
    send_comment_to_remote_author,
    deliver_comment_to_remote_followers,
    deliver_like_to_remote_followers,
    deliver_unlike_to_remote_followers,
    deliver_entry_to_remote_followers,
    deliver_comment_delete_to_remote_followers,
    send_comment_delete_to_remote_author,
    send_comment_like_to_remote_author,
    send_comment_unlike_to_remote_author,
    deliver_comment_like_to_remote_followers,
)
from social.utils.relationships import get_followers, get_following, get_friends
from .serializers import (
    AuthorSerializer,
    AuthorSummarySerializer,
    EntrySerializer,
    EntryCreateSerializer,
    EntryLikeSerializer,
    CommentSerializer,
    CommentCreateSerializer,
    FollowRequestSerializer,
    HostedImageSerializer,
)

import logging
logger = logging.getLogger(__name__)


def normalize_visibility(value):
    if not value:
        return "PUBLIC"
    key = re.sub(r'[^a-z]', '', value.lower())
    return {
        "public": "PUBLIC",
        "unlisted": "UNLISTED",
        "friends": "FRIENDS_ONLY",
        "friendsonly": "FRIENDS_ONLY",
        "deleted": "DELETED",
    }.get(key, "PUBLIC")

def _node_base_url(request=None):
    """
    Resolve canonical node base URL without trailing slash.

    Preference order:
    1) settings.BASE_URL
    2) current request host (for environments where BASE_URL is unset)
    """
    configured = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
    if configured:
        return configured
    if request is not None:
        return request.build_absolute_uri("/").rstrip("/")
    raise ValueError("Cannot construct canonical URL: BASE_URL is not set and no request is available.")

def _api_object_url(path: str, request=None) -> str:
    """Build a full canonical API object URL for this node."""
    base = _node_base_url(request=request)
    normalized = path if path.startswith("/") else f"/{path}"
    return f"{base}{normalized}"

def _reopen_follow_request(follow_request, *, fqid=None, summary=None):
    """
    Reuse a previously rejected FollowRequest as a fresh pending request.
    This preserves the uniqueness constraint while making the request visible again.
    """
    follow_request.status = FollowRequest.Status.PENDING
    follow_request.created_at = timezone.now()
    if fqid:
        follow_request.fqid = fqid
    if summary is not None:
        follow_request.msg_summary = summary
    follow_request.save()
    return follow_request

def _deactivate_follow_request(follow_request):
    """
    Turn an active follow back into an inactive request state.
    This keeps the unique row so a later follow can cleanly become PENDING again.
    """
    follow_request.status = FollowRequest.Status.REJECTED
    follow_request.save(update_fields=["status"])
    return follow_request


class StandardPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'size'
    max_page_size = 100
    page_query_param = 'page'


class AuthorViewSet(viewsets.ModelViewSet):
    queryset = Author.objects.filter(is_local=True)
    serializer_class = AuthorSerializer
    lookup_field = "id"
    pagination_class = StandardPagination

    def list(self, request):
        authors = Author.objects.filter(is_local=True).order_by('created_at')
        
        page = self.paginate_queryset(authors)
        if page is not None:
            serializer = AuthorSerializer(page, many=True)
            return Response({
                "type": "authors",
                "authors": serializer.data
            })
        
        serializer = AuthorSerializer(authors, many=True)
        return Response({
            "type": "authors",
            "authors": serializer.data
        })

    def retrieve(self, request, id=None):
        author = get_object_or_404(Author, id=id)
        serializer = AuthorSerializer(author)
        return Response(serializer.data)

    def update(self, request, id=None):
        author = get_object_or_404(Author, id=id)
        
        if not request.user.is_authenticated or author.user_id != request.user.id:
            return Response(
                {"detail": "You can only update your own profile."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = AuthorSerializer(author, data=request.data, partial=False)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def partial_update(self, request, id=None):
        author = get_object_or_404(Author, id=id)
        
        if not request.user.is_authenticated or author.user_id != request.user.id:
            return Response(
                {"detail": "You can only update your own profile."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = AuthorSerializer(author, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class EntryViewSet(viewsets.ModelViewSet):
    queryset = Entry.objects.all()
    serializer_class = EntrySerializer
    lookup_field = "serial"

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return EntryCreateSerializer
        return EntrySerializer

    def list(self, request, author_id=None):
        author = get_object_or_404(Author, id=author_id) #query author table and find author that matches id
        entries = author.entries.exclude(visibility=EntryVisibility.DELETED).order_by("-published_at")

        is_owner = request.user.is_authenticated and hasattr(request.user, 'author_profile') and request.user.author_profile.id == author.id
    
        if is_owner:
            # owner sees all entries
            entries = entries.all()
        else:
            # For non-owners, check if they are a friend
            is_friend = False
            if request.user.is_authenticated and hasattr(request.user, 'author_profile'):
                current_author = request.user.author_profile
                # check mutual follow (both accepted)
                follows_them = FollowRequest.objects.filter(
                    actor=current_author, object=author, status=FollowRequest.Status.ACCEPTED
                ).exists()
                they_follow_us = FollowRequest.objects.filter(
                    actor=author, object=current_author, status=FollowRequest.Status.ACCEPTED
                ).exists()
                is_friend = follows_them and they_follow_us
            
            if is_friend:
                # friends see public and friends only
                entries = entries.filter(
                    Q(visibility=EntryVisibility.PUBLIC) |
                    Q(visibility=EntryVisibility.FRIENDS_ONLY)
                )
            else:
                # non-friends only see public
                entries = entries.filter(visibility=EntryVisibility.PUBLIC)
        serializer = EntrySerializer(entries, many=True)
        return Response(serializer.data)

    def create(self, request, author_id=None):
        author = get_object_or_404(Author, id=author_id)
        if not request.user.is_authenticated or author.user_id != request.user.id:
            return Response({"detail": "You can only create posts for your own profile."}, status=status.HTTP_403_FORBIDDEN)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        serial = uuid.uuid4().hex
        fqid = _api_object_url(f"/api/authors/{author.id}/posts/{serial}", request=request)

        entry = Entry.objects.create(
            author=author,
            fqid=fqid,
            serial=serial,
            **serializer.validated_data,
        )
        return Response(EntrySerializer(entry).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, author_id=None, serial=None):
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=serial)
        
        if entry.visibility == EntryVisibility.DELETED:
            return Response({"detail": "Entry not found."}, status=status.HTTP_404_NOT_FOUND)
        
        is_owner = request.user.is_authenticated and author.user_id == request.user.id
        is_friend = self._is_friend(request.user, author) if request.user.is_authenticated else False
        
        if entry.visibility == EntryVisibility.FRIENDS_ONLY:
            if not is_owner and not is_friend:
                return Response({"detail": "Entry not found."}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = EntrySerializer(entry)
        return Response(serializer.data)

    def _is_friend(self, user, author):
        if not hasattr(user, 'author_profile'):
            return False
        current_author = user.author_profile
        follows_them = FollowRequest.objects.filter(
            actor=current_author, object=author, status=FollowRequest.Status.ACCEPTED
        ).exists()
        they_follow_us = FollowRequest.objects.filter(
            actor=author, object=current_author, status=FollowRequest.Status.ACCEPTED
        ).exists()
        return follows_them and they_follow_us

    def update(self, request, author_id=None, serial=None):
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=serial)
        
        if not request.user.is_authenticated or author.user_id != request.user.id:
            return Response(
                {"detail": "You can only update your own entries."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if entry.visibility == EntryVisibility.DELETED:
            return Response({"detail": "Cannot update deleted entry."}, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = EntryCreateSerializer(entry, data=request.data, partial=False)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(EntrySerializer(entry).data)

    def partial_update(self, request, author_id=None, serial=None):
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=serial)
        
        if not request.user.is_authenticated or author.user_id != request.user.id:
            return Response(
                {"detail": "You can only update your own entries."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if entry.visibility == EntryVisibility.DELETED:
            return Response({"detail": "Cannot update deleted entry."}, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = EntryCreateSerializer(entry, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(EntrySerializer(entry).data)

    def destroy(self, request, author_id=None, serial=None):
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=serial)
        
        if not request.user.is_authenticated or author.user_id != request.user.id:
            return Response(
                {"detail": "You can only delete your own entries."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        entry.soft_delete()
        deliver_entry_to_remote_followers(entry)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EntryLikeViewSet(viewsets.ModelViewSet):
    queryset = EntryLike.objects.all()
    serializer_class = EntryLikeSerializer
    pagination_class = StandardPagination

    def list(self, request, author_id=None, entry_serial=None):
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=entry_serial)
        
        likes = entry.likes.order_by('-created_at')
        
        page = request.query_params.get('page', 1)
        size = request.query_params.get('size', 50)
        
        paginator = StandardPagination()
        paginator.page_size = int(size)
        page_data = paginator.paginate_queryset(likes, request)
        
        serializer = EntryLikeSerializer(page_data, many=True)
        return Response({
            "type": "likes",
            "page_number": int(page),
            "size": int(size),
            "count": likes.count(),
            "src": serializer.data
        })

    def create(self, request, author_id=None, entry_serial=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        if not hasattr(request.user, 'author_profile'):
            return Response({"detail": "No author profile found."}, status=status.HTTP_400_BAD_REQUEST)
        
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=entry_serial)
        current_author = request.user.author_profile
        
        if EntryLike.objects.filter(entry=entry, author=current_author).exists():
            return Response({"detail": "Already liked."}, status=status.HTTP_400_BAD_REQUEST)
        
        like_id = uuid.uuid4().hex
        fqid = _api_object_url(f"/api/authors/{current_author.id}/liked/{like_id}", request=request)
        
        like = EntryLike.objects.create(
            fqid=fqid,
            entry=entry,
            author=current_author
        )
        serializer = EntryLikeSerializer(like)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def destroy(self, request, author_id=None, entry_serial=None, pk=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=entry_serial)
        
        if not hasattr(request.user, 'author_profile'):
            return Response({"detail": "No author profile found."}, status=status.HTTP_400_BAD_REQUEST)
        
        current_author = request.user.author_profile
        like = get_object_or_404(EntryLike, entry=entry, author=current_author)
        
        like.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommentViewSet(viewsets.ModelViewSet):
    queryset = Comment.objects.filter(is_deleted=False)
    serializer_class = CommentSerializer
    pagination_class = StandardPagination

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return CommentCreateSerializer
        return CommentSerializer
    
    def _can_access_entry(self, request, entry):
        """Check if user can access this entry and its comments"""
        if entry.visibility == EntryVisibility.PUBLIC:
            return True
        
        if entry.visibility == EntryVisibility.UNLISTED:
            return True
        
        if entry.visibility == EntryVisibility.FRIENDS_ONLY:
            if not request.user.is_authenticated:
                return False
            if not hasattr(request.user, 'author_profile'):
                return False
            
            current_author = request.user.author_profile
            is_owner = entry.author.user_id == request.user.id
            if is_owner:
                return True
            
            # Check if they are friends
            follows_them = FollowRequest.objects.filter(
                actor=current_author, object=entry.author, status=FollowRequest.Status.ACCEPTED
            ).exists()
            they_follow_us = FollowRequest.objects.filter(
                actor=entry.author, object=current_author, status=FollowRequest.Status.ACCEPTED
            ).exists()
            return follows_them and they_follow_us
        
        if entry.visibility == EntryVisibility.DELETED:
            return False
        
        return False

    def list(self, request, author_id=None, entry_serial=None):
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=entry_serial)
        
        if not self._can_access_entry(request, entry):
            return Response(
                {"detail": "You do not have permission to view comments on this entry."},
                status=status.HTTP_403_FORBIDDEN,
            )

        comments = entry.comments.filter(is_deleted=False).order_by('-created_at')
        
        page = request.query_params.get('page', 1)
        size = request.query_params.get('size', 5)
        
        paginator = StandardPagination()
        paginator.page_size = int(size)
        page_data = paginator.paginate_queryset(comments, request)
        
        serializer = CommentSerializer(page_data, many=True)
        return Response({
            "type": "comments",
            "page_number": int(page),
            "size": int(size),
            "count": comments.count(),
            "src": serializer.data
        })

    def create(self, request, author_id=None, entry_serial=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        if not hasattr(request.user, 'author_profile'):
            return Response({"detail": "No author profile found."}, status=status.HTTP_400_BAD_REQUEST)
        
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=entry_serial)

        if not self._can_access_entry(request, entry):
            return Response(
                {"detail": "You do not have permission to comment on this entry."},
                status=status.HTTP_403_FORBIDDEN,
            )

        current_author = request.user.author_profile
        
        serializer = CommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        comment_id = uuid.uuid4().hex
        fqid = _api_object_url(f"/api/authors/{current_author.id}/commented/{comment_id}", request=request)
        
        comment = Comment.objects.create(
            fqid=fqid,
            author=current_author,
            entry=entry,
            **serializer.validated_data
        )
        return Response(CommentSerializer(comment).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, author_id=None, entry_serial=None, pk=None):
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=entry_serial)

        if not self._can_access_entry(request, entry):
            return Response(
                {"detail": "You do not have permission to view this comment."},
                status=status.HTTP_403_FORBIDDEN,
            )

        comment = get_object_or_404(Comment, entry=entry, pk=pk, is_deleted=False)
        
        serializer = CommentSerializer(comment)
        return Response(serializer.data)

    def update(self, request, author_id=None, entry_serial=None, pk=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=entry_serial)
        if entry.visibility == EntryVisibility.DELETED:
            return Response(
                {"detail": "Cannot modify comments on a deleted entry."},
                status=status.HTTP_403_FORBIDDEN,
            )

        comment = get_object_or_404(Comment, entry=entry, pk=pk, is_deleted=False)
        
        if not hasattr(request.user, 'author_profile') or comment.author_id != request.user.author_profile.id:
            return Response(
                {"detail": "You can only update your own comments."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = CommentCreateSerializer(comment, data=request.data, partial=False)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(CommentSerializer(comment).data)

    def destroy(self, request, author_id=None, entry_serial=None, pk=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        author = get_object_or_404(Author, id=author_id)
        entry = get_object_or_404(Entry, author=author, serial=entry_serial)

        if entry.visibility == EntryVisibility.DELETED:
            return Response(
                {"detail": "Cannot modify comments on a deleted entry."},
                status=status.HTTP_403_FORBIDDEN,
        )
        comment = get_object_or_404(Comment, entry=entry, pk=pk, is_deleted=False)
        
        if not hasattr(request.user, 'author_profile') or comment.author_id != request.user.author_profile.id:
            return Response(
                {"detail": "You can only delete your own comments."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        comment.soft_delete()
        current_author = request.user.author_profile
        if not entry.author.is_local:
            send_comment_delete_to_remote_author(current_author, comment, entry)
        else:
            deliver_comment_delete_to_remote_followers(comment, entry)
        return Response(status=status.HTTP_204_NO_CONTENT)


class FollowRequestViewSet(viewsets.ModelViewSet):
    queryset = FollowRequest.objects.all()
    serializer_class = FollowRequestSerializer
    lookup_field = "id"

    def list(self, request, author_id=None):
        author = get_object_or_404(Author, id=author_id)
        
        if not request.user.is_authenticated or author.user_id != request.user.id:
            return Response(
                {"detail": "You can only view your own follow requests."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        follow_requests = FollowRequest.objects.filter(
            object=author,
            status=FollowRequest.Status.PENDING
        ).order_by('-created_at')
        
        serializer = FollowRequestSerializer(follow_requests, many=True)
        return Response(serializer.data)

    def create(self, request, author_id=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        if not hasattr(request.user, 'author_profile'):
            return Response({"detail": "No author profile found."}, status=status.HTTP_400_BAD_REQUEST)
        
        target_author = get_object_or_404(Author, id=author_id)
        current_author = request.user.author_profile
        
        if current_author.id == target_author.id:
            return Response({"detail": "Cannot follow yourself."}, status=status.HTTP_400_BAD_REQUEST)
        
        existing = FollowRequest.objects.filter(actor=current_author, object=target_author).first()
        if existing:
            if existing.status == FollowRequest.Status.ACCEPTED:
                return Response({"detail": "Already following."}, status=status.HTTP_400_BAD_REQUEST)
            elif existing.status == FollowRequest.Status.PENDING:
                return Response({"detail": "Follow request already pending."}, status=status.HTTP_400_BAD_REQUEST)
            elif existing.status == FollowRequest.Status.REJECTED:
                _reopen_follow_request(
                    existing,
                    fqid=_api_object_url(f"/api/authors/{target_author.id}/followers/{current_author.id}", request=request),
                    summary=f"{current_author.display_name} wants to follow {target_author.display_name}",
                )
                serializer = FollowRequestSerializer(existing)
                return Response(serializer.data, status=status.HTTP_201_CREATED)
        
        fqid = _api_object_url(f"/api/authors/{target_author.id}/followers/{current_author.id}", request=request)
        
        follow_request = FollowRequest.objects.create(
            fqid=fqid,
            actor=current_author,
            object=target_author,
            msg_summary=f"{current_author.display_name} wants to follow {target_author.display_name}",
            status=FollowRequest.Status.PENDING
        )
        serializer = FollowRequestSerializer(follow_request)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, author_id=None, id=None):
        author = get_object_or_404(Author, id=author_id)
        follow_request = get_object_or_404(FollowRequest, id=id, object=author)
        
        serializer = FollowRequestSerializer(follow_request)
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def accept(self, request, author_id=None, id=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        author = get_object_or_404(Author, id=author_id)
        
        if author.user_id != request.user.id:
            return Response(
                {"detail": "You can only accept follow requests sent to you."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        follow_request = get_object_or_404(FollowRequest, id=id, object=author)
        
        if follow_request.status != FollowRequest.Status.PENDING:
            return Response({"detail": "Follow request is not pending."}, status=status.HTTP_400_BAD_REQUEST)
        
        follow_request.status = FollowRequest.Status.ACCEPTED
        follow_request.save()
        
        return Response({"detail": "Follow request accepted."})

    @action(detail=True, methods=["post"])
    def reject(self, request, author_id=None, id=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        author = get_object_or_404(Author, id=author_id)
        
        if author.user_id != request.user.id:
            return Response(
                {"detail": "You can only reject follow requests sent to you."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        follow_request = get_object_or_404(FollowRequest, id=id, object=author)
        
        if follow_request.status != FollowRequest.Status.PENDING:
            return Response({"detail": "Follow request is not pending."}, status=status.HTTP_400_BAD_REQUEST)
        
        follow_request.status = FollowRequest.Status.REJECTED
        follow_request.save()
        
        return Response({"detail": "Follow request rejected."})

    def destroy(self, request, author_id=None, id=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        author = get_object_or_404(Author, id=author_id)
        follow_request = get_object_or_404(FollowRequest, id=id)
        
        is_actor = hasattr(request.user, 'author_profile') and follow_request.actor_id == request.user.author_profile.id
        is_object = author.user_id == request.user.id and follow_request.object_id == author.id
        
        if not is_actor and not is_object:
            return Response(
                {"detail": "Not authorized to delete this follow request."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        follow_request.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FollowersViewSet(viewsets.ViewSet):
    def list(self, request, author_id=None):
        author = get_object_or_404(Author, id=author_id)
        
        accepted_follows = FollowRequest.objects.filter(
            object=author,
            status=FollowRequest.Status.ACCEPTED
        ).select_related('actor')
        
        followers = [fr.actor for fr in accepted_follows]
        serializer = AuthorSummarySerializer(followers, many=True)
        
        return Response({
            "type": "followers",
            "followers": serializer.data
        })

    def retrieve(self, request, author_id=None, follower_id=None):
        author = get_object_or_404(Author, id=author_id)
        
        if follower_id:
            decoded_id = unquote(str(follower_id))
            if decoded_id.startswith('http'):
                follower = get_object_or_404(Author, fqid=decoded_id)
            else:
                follower = get_object_or_404(Author, id=follower_id)
        else:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        
        is_follower = FollowRequest.objects.filter(
            actor=follower,
            object=author,
            status=FollowRequest.Status.ACCEPTED
        ).exists()
        
        if not is_follower:
            return Response({"detail": "Not a follower."}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = AuthorSerializer(follower)
        return Response(serializer.data)

    def update(self, request, author_id=None, follower_id=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        author = get_object_or_404(Author, id=author_id)
        
        if author.user_id != request.user.id:
            return Response(
                {"detail": "You can only accept followers for your own profile."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if follower_id:
            decoded_id = unquote(str(follower_id))
            if decoded_id.startswith('http'):
                follower = get_object_or_404(Author, fqid=decoded_id)
            else:
                follower = get_object_or_404(Author, id=follower_id)
        else:
            return Response({"detail": "Follower ID required."}, status=status.HTTP_400_BAD_REQUEST)
        
        follow_request = FollowRequest.objects.filter(
            actor=follower,
            object=author,
            status=FollowRequest.Status.PENDING
        ).first()
        
        if not follow_request:
            return Response({"detail": "No pending follow request found."}, status=status.HTTP_404_NOT_FOUND)
        
        follow_request.status = FollowRequest.Status.ACCEPTED
        follow_request.save()
        
        serializer = AuthorSerializer(follower)
        return Response(serializer.data)

    def destroy(self, request, author_id=None, follower_id=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        author = get_object_or_404(Author, id=author_id)
        
        if author.user_id != request.user.id:
            return Response(
                {"detail": "You can only manage followers for your own profile."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if follower_id:
            decoded_id = unquote(str(follower_id))
            if decoded_id.startswith('http'):
                follower = get_object_or_404(Author, fqid=decoded_id)
            else:
                follower = get_object_or_404(Author, id=follower_id)
        else:
            return Response({"detail": "Follower ID required."}, status=status.HTTP_400_BAD_REQUEST)
        
        follow_request = FollowRequest.objects.filter(
            actor=follower,
            object=author
        ).first()
        
        if not follow_request:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        
        follow_request.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FollowingViewSet(viewsets.ViewSet):
    def list(self, request, author_id=None):
        author = get_object_or_404(Author, id=author_id)
        
        accepted_follows = FollowRequest.objects.filter(
            actor=author,
            status=FollowRequest.Status.ACCEPTED
        ).select_related('object')
        
        following = [fr.object for fr in accepted_follows]
        serializer = AuthorSummarySerializer(following, many=True)
        
        return Response({
            "type": "following",
            "following": serializer.data
        })

    def retrieve(self, request, author_id=None, following_fqid=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        author = get_object_or_404(Author, id=author_id)
        
        if author.user_id != request.user.id:
            return Response(
                {"detail": "You can only check your own following."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if following_fqid:
            decoded_id = unquote(str(following_fqid))
            if decoded_id.startswith('http'):
                target = get_object_or_404(Author, fqid=decoded_id)
            else:
                target = get_object_or_404(Author, id=following_fqid)
        else:
            return Response({"detail": "Target ID required."}, status=status.HTTP_400_BAD_REQUEST)
        
        is_following = FollowRequest.objects.filter(
            actor=author,
            object=target,
            status=FollowRequest.Status.ACCEPTED
        ).exists()
        
        if not is_following:
            return Response({"detail": "Not following."}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = AuthorSerializer(target)
        return Response(serializer.data)

    def update(self, request, author_id=None, following_fqid=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        if not hasattr(request.user, 'author_profile'):
            return Response({"detail": "No author profile found."}, status=status.HTTP_400_BAD_REQUEST)
        
        author = get_object_or_404(Author, id=author_id)
        
        if author.user_id != request.user.id:
            return Response(
                {"detail": "You can only follow from your own profile."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if following_fqid:
            decoded_id = unquote(str(following_fqid))
            if decoded_id.startswith('http'):
                target = get_object_or_404(Author, fqid=decoded_id)
            else:
                target = get_object_or_404(Author, id=following_fqid)
        else:
            return Response({"detail": "Target ID required."}, status=status.HTTP_400_BAD_REQUEST)
        
        if author.id == target.id:
            return Response({"detail": "Cannot follow yourself."}, status=status.HTTP_400_BAD_REQUEST)
        
        existing = FollowRequest.objects.filter(actor=author, object=target).first()
        if existing:
            if existing.status == FollowRequest.Status.ACCEPTED:
                return Response({"detail": "Already following."}, status=status.HTTP_400_BAD_REQUEST)
            elif existing.status == FollowRequest.Status.PENDING:
                return Response({"detail": "Follow request already pending."}, status=status.HTTP_400_BAD_REQUEST)
            elif existing.status == FollowRequest.Status.REJECTED:
                _reopen_follow_request(
                    existing,
                    fqid=_api_object_url(f"/api/authors/{target.id}/followers/{author.id}", request=request),
                    summary=f"{author.display_name} wants to follow {target.display_name}",
                )
                if not target.is_local:
                    existing.status = FollowRequest.Status.ACCEPTED
                    existing.save(update_fields=["status"])
                    send_follow_to_remote_author(author, target)
                serializer = FollowRequestSerializer(existing)
                return Response(serializer.data, status=status.HTTP_201_CREATED)
        
        fqid = _api_object_url(f"/api/authors/{target.id}/followers/{author.id}", request=request)
        
        initial_status = FollowRequest.Status.ACCEPTED if not target.is_local else FollowRequest.Status.PENDING
        follow_request = FollowRequest.objects.create(
            fqid=fqid,
            actor=author,
            object=target,
            msg_summary=f"{author.display_name} wants to follow {target.display_name}",
            status=initial_status,
        )
        if not target.is_local:
            send_follow_to_remote_author(author, target)
        serializer = FollowRequestSerializer(follow_request)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def destroy(self, request, author_id=None, following_fqid=None):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        
        author = get_object_or_404(Author, id=author_id)
        
        if author.user_id != request.user.id:
            return Response(
                {"detail": "You can only unfollow from your own profile."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if following_fqid:
            decoded_id = unquote(str(following_fqid))
            if decoded_id.startswith('http'):
                target = get_object_or_404(Author, fqid=decoded_id)
            else:
                target = get_object_or_404(Author, id=following_fqid)
        else:
            return Response({"detail": "Target ID required."}, status=status.HTTP_400_BAD_REQUEST)
        
        follow_request = FollowRequest.objects.filter(
            actor=author,
            object=target
        ).first()
        
        if not follow_request:
            return Response({"detail": "Not following."}, status=status.HTTP_404_NOT_FOUND)
        
        if not target.is_local:
            send_unfollow_to_remote_author(author, target)
        follow_request.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class LikedViewSet(viewsets.ViewSet):
    def list(self, request, author_id=None):
        author = get_object_or_404(Author, id=author_id)
        
        likes = EntryLike.objects.filter(author=author).order_by('-created_at')
        
        page = request.query_params.get('page', 1)
        size = request.query_params.get('size', 50)
        
        paginator = StandardPagination()
        paginator.page_size = int(size)
        page_data = paginator.paginate_queryset(likes, request)
        
        serializer = EntryLikeSerializer(page_data, many=True)
        return Response({
            "type": "likes",
            "page_number": int(page),
            "size": int(size),
            "count": likes.count(),
            "src": serializer.data
        })

class InboxView(APIView):
    """
    Handle remote Post, follow, like, comment from other nodes.
    Requires valid HTTP Basic Auth credentials matching an active, approved Node.
    """
    authentication_classes = [NodeAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def authenticate_remote_node(self, request):
        """
        Returns the Node that authenticated this request (set by NodeAuthentication),
        or None if the requester is not a remote node (e.g. a local session user).
        """
        # NodeAuthentication sets request.auth to the matched Node object
        if hasattr(request, 'auth') and isinstance(request.auth, Node):
            return request.auth
        return None

    def post(self, request, author_id):
        author = get_object_or_404(Author, id=author_id)
        data = request.data
        activity_type = (data.get("type") or "").capitalize()

        if not activity_type:
            return Response({"detail": "Activity type is required."}, status=status.HTTP_400_BAD_REQUEST)
        
        actor_raw = data.get("actor") or data.get("author") or {}
        actor_fqid = actor_raw.get("id") if isinstance(actor_raw, dict) else actor_raw
        if not actor_fqid:
            return Response(
                {"detail": "Missing actor."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # By the time we reach here, NodeAuthentication + IsAuthenticated have already
        # verified the request comes from a known, active, approved node.
        # We still check here to guard against session-authenticated local users
        # accidentally hitting this endpoint.
        if not self.authenticate_remote_node(request):
            return Response(
                {"detail": "This endpoint requires node-level authentication."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if activity_type == "Follow":
            return self._handle_follow(request, author, data)
        elif activity_type == "Accept":
            return self._handle_accept(request, author, data)
        elif activity_type in ("Unfollow", "Undo"):
            return self._handle_unfollow(request, author, data)
        elif activity_type == "Reject":
            return self._handle_reject(request, author, data)
        elif activity_type in ['Post', 'Entry']:
            return self._handle_post(request, author, data)
        elif activity_type == "Like":
            return self._handle_like(request, author, data)
        elif activity_type == "Unlike":
            return self._handle_unlike(request, author, data)
        elif activity_type == "Comment":
            return self._handle_comment(request, author, data)
        elif activity_type == "Delete":
            return self._handle_delete(request, author, data)
        else:
            return Response({"detail": f"Unsupported activity type: {activity_type}"}, status=status.HTTP_400_BAD_REQUEST)
    
    # Handle put request
    def put(self, request, author_id):
        return self.post(request, author_id)

    def _handle_reject(self, request, target_author, data):
        """
        Process a Reject activity from a remote node.
        The remote node rejected our follow request — set local FollowRequest to REJECTED
        so the button shows 'Follow' again and the user can re-request.
        """
        actor_raw = data.get("actor") or {}  # remote author who rejected
        actor_fqid = actor_raw.get("id") if isinstance(actor_raw, dict) else actor_raw
        
        obj = data.get("object", {})
        our_author_fqid = obj.get("actor") if isinstance(obj, dict) else None

        if not actor_fqid:
            return Response({"detail": "Missing actor."}, status=status.HTTP_400_BAD_REQUEST)

        remote_author = Author.objects.filter(fqid=actor_fqid).first()
        if not remote_author:
            return Response({"detail": "Remote author not found."}, status=status.HTTP_200_OK)

        local_author = (
            Author.objects.filter(fqid=our_author_fqid, is_local=True).first()
            if our_author_fqid else target_author
        )
        if not local_author:
            return Response({"detail": "Local author not found."}, status=status.HTTP_200_OK)

        follow_req = FollowRequest.objects.filter(
            actor=local_author, object=remote_author,
        ).first()
        if follow_req:
            _deactivate_follow_request(follow_req)  # sets to REJECTED so button shows Follow

        return Response({"detail": "Follow request rejected."}, status=status.HTTP_200_OK)

    def _handle_follow(self, request, target_author, data):
        actor_raw = data.get("actor") or data.get("author") or {}
        actor_fqid = actor_raw.get("id") if isinstance(actor_raw, dict) else actor_raw
        if not actor_fqid:
            return Response({"detail": "Missing actor."}, status=status.HTTP_400_BAD_REQUEST)

        actor_data = actor_raw if isinstance(actor_raw, dict) else {"id": actor_fqid}
        actor = Author.objects.filter(fqid=actor_fqid).first()
        if not actor:
            actor = get_or_create_remote_author(actor_data)

        if not actor:
            return Response({"detail": "Actor not found."}, status=status.HTTP_400_BAD_REQUEST)

        # Handle existing follow relationships
        existing = FollowRequest.objects.filter(actor=actor, object=target_author).first()
        if existing:
            if existing.status == FollowRequest.Status.PENDING:
                # Already awaiting approval: no action needed
                return Response({"detail": "Follow request already exists."}, status=status.HTTP_200_OK)
            elif existing.status == FollowRequest.Status.REJECTED:
                # Re-request after being rejected: reset to pending
                _reopen_follow_request(
                    existing,
                    fqid=data.get("id") or f"{actor_fqid}/follow/{target_author.fqid}",
                    summary=data.get("summary"),
                )
                return Response({"detail": "Follow request received."}, status=status.HTTP_200_OK)
            elif existing.status == FollowRequest.Status.ACCEPTED:
                # Actor is re-following after a previous accepted follow (they unfollowed
                # but their DELETE didn't reach us, or the remote row was stale).
                # Reset to PENDING so the local author can re-approve.
                existing.status = FollowRequest.Status.PENDING
                existing.created_at = timezone.now()
                existing.save(update_fields=["status", "created_at"])
                return Response({"detail": "Follow request received."}, status=status.HTTP_200_OK)

        fqid = data.get("id") or f"{actor_fqid}/follow/{target_author.fqid}"
        FollowRequest.objects.create(
            fqid=fqid,
            actor=actor,
            object=target_author,
            status=FollowRequest.Status.PENDING,
        )
        return Response({"detail": "Follow request received."}, status=status.HTTP_201_CREATED)
    
    def _handle_accept(self, request, target_author, data):
        """
        Process an Accept activity from a remote node.
        The remote node accepted our follow request — update local FollowRequest to ACCEPTED.
        """
        actor_fqid = data.get("actor") 
        obj = data.get("object", {})

        if isinstance(obj, dict):
            our_author_fqid = obj.get("actor")
        else:
            our_author_fqid = None

        if not actor_fqid:
            return Response({"detail": "Missing actor."}, status=status.HTTP_400_BAD_REQUEST)

        remote_author = Author.objects.filter(fqid=actor_fqid).first()
        if not remote_author:
            return Response({"detail": "Remote author not found."}, status=status.HTTP_400_BAD_REQUEST)

        # Resolve who sent the original follow 
        if our_author_fqid:
            local_author = Author.objects.filter(fqid=our_author_fqid, is_local=True).first()
        else:
            local_author = target_author

        if not local_author:
            return Response({"detail": "Local author not found."}, status=status.HTTP_400_BAD_REQUEST)

        follow_request = FollowRequest.objects.filter(
            actor=local_author,
            object=remote_author,
            status=FollowRequest.Status.PENDING,
        ).first()

        if not follow_request:
            return Response({"detail": "Follow already accepted or not found."}, status=status.HTTP_200_OK)

        follow_request.status = FollowRequest.Status.ACCEPTED
        follow_request.save()
        return Response({"detail": "Follow request accepted."}, status=status.HTTP_200_OK)
    
    def _handle_unfollow(self, request, target_author, data):
        actor_fqid = data.get("actor")
        if not actor_fqid:
            return Response({"detail": "Missing actor."}, status=status.HTTP_400_BAD_REQUEST)

        actor = Author.objects.filter(fqid=actor_fqid).first()
        if not actor:
            return Response({"detail": "Actor not found."}, status=status.HTTP_404_NOT_FOUND)

        FollowRequest.objects.filter(actor=actor, object=target_author).delete()
        return Response({"detail": "Unfollowed."}, status=status.HTTP_200_OK)

    def _handle_like(self, request, target_author, data):
        """
        Process a Like activity. Object can be an Entry or a Comment fqid.
        """
        actor_raw = data.get("actor") or data.get("author") or {}
        actor_fqid = actor_raw.get("id") if isinstance(actor_raw, dict) else actor_raw
        obj_raw = data.get("object") or {}
        object_fqid = obj_raw.get("id") if isinstance(obj_raw, dict) else obj_raw

        if not actor_fqid or not object_fqid:
            return Response({"detail": "Missing actor or object."}, status=status.HTTP_400_BAD_REQUEST)

        actor = Author.objects.filter(fqid=actor_fqid).first() or get_or_create_remote_author(
            actor_raw if isinstance(actor_raw, dict) else {"id": actor_fqid}
        )
        if not actor:
            return Response({"detail": "Actor not found."}, status=status.HTTP_400_BAD_REQUEST)

        like_fqid = data.get("id") or f"{actor_fqid}/liked/{uuid.uuid4().hex}"

        # Check if it's an entry like
        entry = Entry.objects.filter(fqid=object_fqid).first()
        if entry:
            if EntryLike.objects.filter(entry=entry, author=actor).exists():
                return Response({"detail": "Already liked."}, status=status.HTTP_200_OK)
            EntryLike.objects.create(fqid=like_fqid, entry=entry, author=actor)
            return Response({"detail": "Like received."}, status=status.HTTP_201_CREATED)

        # Check if it's a comment like
        comment = Comment.objects.filter(fqid=object_fqid).first()
        if comment:
            if CommentLike.objects.filter(comment=comment, author=actor).exists():
                return Response({"detail": "Already liked."}, status=status.HTTP_200_OK)
            CommentLike.objects.create(fqid=like_fqid, comment=comment, author=actor)
            return Response({"detail": "Comment like received."}, status=status.HTTP_201_CREATED)

        return Response({"detail": "Object not found."}, status=status.HTTP_404_NOT_FOUND)

    def _handle_unlike(self, request, target_author, data):
        """
        Handle inbound unlike payloads from external nodes. Deletes like for comment or entry
        """
        actor_raw = data.get("actor") or data.get("author") or {}
        actor_fqid = actor_raw.get("id") if isinstance(actor_raw, dict) else actor_raw

        obj_raw = data.get("object") or {}
        object_fqid = obj_raw.get("id") if isinstance(obj_raw, dict) else obj_raw

        if not actor_fqid or not object_fqid:
            return Response({"detail": "Missing actor or object."}, status=status.HTTP_400_BAD_REQUEST)
        
        actor = Author.objects.filter(fqid=actor_fqid).first()
        if not actor:
            return Response({"detail": "Actor not found."}, status=status.HTTP_200_OK)
        
        # Delete like from entry first
        entry = Entry.objects.filter(fqid=object_fqid).first()
        if entry:
            EntryLike.objects.filter(entry=entry, author=actor).delete()
            return Response({"detail": "Like removed."}, status=status.HTTP_200_OK)

        # Delete like from comment
        comment = Comment.objects.filter(fqid=object_fqid).first()
        if comment:
            CommentLike.objects.filter(comment=comment, author=actor).delete()
            return Response({"detail": "Comment like removed."}, status=status.HTTP_200_OK)

        return Response({"detail": "Like not found."}, status=status.HTTP_200_OK)


    def _handle_delete(self, request, target_author, data):
        """
        Process a Delete activity. Soft-deletes the entry or comment if the actor matches.
        """
        actor_raw = data.get("actor") or data.get("author") or {}
        actor_fqid = actor_raw.get("id") if isinstance(actor_raw, dict) else actor_raw
        obj_raw = data.get("object") or {}
        object_fqid = obj_raw.get("id") if isinstance(obj_raw, dict) else obj_raw
        if not actor_fqid or not object_fqid:
            return Response({"detail": "Missing actor or object."}, status=status.HTTP_400_BAD_REQUEST)

        entry = Entry.objects.filter(fqid=object_fqid).first()
        if entry:
            if entry.author.fqid == actor_fqid:
                entry.soft_delete()
            return Response({"detail": "Entry deleted."}, status=status.HTTP_200_OK)

        comment = Comment.objects.filter(fqid=object_fqid, is_deleted=False).first()
        if comment:
            if comment.author.fqid == actor_fqid:
                comment.soft_delete()
            return Response({"detail": "Comment deleted."}, status=status.HTTP_200_OK)

        return Response({"detail": "Object not found."}, status=status.HTTP_404_NOT_FOUND)

    def _handle_comment(self, request, target_author, data):
        """
        Process a Comment activity from a remote node.
        Creates a local Comment so it appears on the post.
        """
        actor_raw = data.get("actor") or data.get("author") or {}
        actor_fqid = actor_raw.get("id") if isinstance(actor_raw, dict) else actor_raw
        obj_raw = data.get("object") or data.get("entry") or {}
        object_fqid = obj_raw.get("id") if isinstance(obj_raw, dict) else obj_raw
        comment_text = data.get("comment") or data.get("content") or ""
        content_type = data.get("contentType", "text/plain")
        comment_fqid = data.get("id")

        if not actor_fqid or not object_fqid:
            return Response({"detail": "Missing actor or object."}, status=status.HTTP_400_BAD_REQUEST)

        actor = Author.objects.filter(fqid=actor_fqid).first() or get_or_create_remote_author(
            actor_raw if isinstance(actor_raw, dict) else {"id": actor_fqid}
        )
        if not actor:
            return Response({"detail": "Actor not found."}, status=status.HTTP_400_BAD_REQUEST)

        entry = Entry.objects.filter(fqid=object_fqid).first()
        if not entry:
            return Response({"detail": "Entry not found."}, status=status.HTTP_404_NOT_FOUND)

        if comment_fqid and Comment.objects.filter(fqid=comment_fqid).exists():
            return Response({"detail": "Comment already exists."}, status=status.HTTP_200_OK)

        if not comment_fqid:
            comment_fqid = f"{actor_fqid}/commented/{uuid.uuid4().hex}"

        Comment.objects.create(
            fqid=comment_fqid,
            author=actor,
            entry=entry,
            content=comment_text,
            content_type=content_type,
        )
        return Response({"detail": "Comment received."}, status=status.HTTP_201_CREATED)

    def _handle_post(self, request, target_author, data):
        # Store a remote post in the local DB so it shows in streams
        actor_raw = data.get("actor") or data.get("author") or {}
        actor_fqid = actor_raw.get("id") if isinstance(actor_raw, dict) else actor_raw
        if not actor_fqid:
            return Response({"detail": "Missing actor."}, status=status.HTTP_400_BAD_REQUEST)

        author = Author.objects.filter(fqid=actor_fqid).first()
        if not author:
            author = get_or_create_remote_author(actor_raw if isinstance(actor_raw, dict) else {"id": actor_fqid})
        if not author:
            return Response({"detail": "Author not found."}, status=status.HTTP_400_BAD_REQUEST)

        fqid = data.get("id") or f"{author.fqid.rstrip('/')}/posts/{uuid.uuid4().hex}"
        # If the remote fqid is somehow too long for our DB field, generate a local one
        if len(fqid) > 512:
            fqid = f"{author.fqid.rstrip('/')}/posts/{uuid.uuid4().hex}"

        raw_image = data.get("image") or data.get("imageUrl") or ""
        # Skip images that are too long for the DB field (e.g. base64 data URLs)
        image_url = raw_image if len(raw_image) <= 512 else ""

        content_type = data.get("contentType", "text/plain")
        # Some nodes place image URLs directly in content for image/* posts.
        if not image_url and isinstance(data.get("content"), str) and str(content_type).startswith("image/"):
            image_url = data.get("content", "")

        visibility = normalize_visibility(data.get("visibility"))

        fields = {
            "title": data.get("title", ""),
            "content": data.get("content", ""),
            "content_type": content_type,
            "image": image_url,
            "visibility": visibility,
        }

        if Entry.objects.filter(fqid=fqid).exists():
            if visibility == "DELETED":
                existing = Entry.objects.filter(fqid=fqid).exclude(visibility="DELETED").first()
                if existing:
                    existing.soft_delete()
                return Response({"detail": "Post deleted."}, status=status.HTTP_200_OK)
            entry = Entry.objects.filter(fqid=fqid).exclude(visibility="DELETED").first()
            if entry:
                Entry.objects.filter(pk=entry.pk).update(**fields)
                self._ingest_embedded_interactions(entry, data)
            return Response({"detail": "Post updated."}, status=status.HTTP_200_OK)

        serial = fqid.rstrip("/").split("/")[-1]
        try:
            entry = Entry.objects.create(fqid=fqid, serial=serial, author=author, **fields)
            self._ingest_embedded_interactions(entry, data)
        except Exception as e:
            logger.error(f"Failed to create remote entry {fqid}: {e}")
            return Response({"detail": "Failed to store post."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"detail": "Post received."}, status=status.HTTP_201_CREATED)

    def _ingest_embedded_interactions(self, entry, data):
        """
        Some nodes (e.g. wheat) embed likes and comments directly inside the entry payload
        as paginated collections. Parse and store them so they appear locally without
        requiring separate inbox POSTs.
        """
        # Embedded likes 
        likes_src = (data.get("likes") or {}).get("src") or []
        for like_data in likes_src:
            like_author_raw = like_data.get("author") or like_data.get("actor") or {}
            like_author_fqid = like_author_raw.get("id") if isinstance(like_author_raw, dict) else like_author_raw
            if not like_author_fqid:
                continue
            like_author = Author.objects.filter(fqid=like_author_fqid).first() or get_or_create_remote_author(
                like_author_raw if isinstance(like_author_raw, dict) else {"id": like_author_fqid}
            )
            if not like_author:
                continue
            if not EntryLike.objects.filter(entry=entry, author=like_author).exists():
                like_fqid = like_data.get("id") or f"{like_author_fqid}/liked/{uuid.uuid4().hex}"
                try:
                    EntryLike.objects.create(fqid=like_fqid, entry=entry, author=like_author)
                except Exception as e:
                    logger.warning(f"Could not store embedded like {like_fqid}: {e}")

        # Embedded comments 
        comments_src = (data.get("comments") or {}).get("src") or []
        for comment_data in comments_src:
            comment_author_raw = comment_data.get("author") or comment_data.get("actor") or {}
            comment_author_fqid = comment_author_raw.get("id") if isinstance(comment_author_raw, dict) else comment_author_raw
            if not comment_author_fqid:
                continue
            comment_author = Author.objects.filter(fqid=comment_author_fqid).first() or get_or_create_remote_author(
                comment_author_raw if isinstance(comment_author_raw, dict) else {"id": comment_author_fqid}
            )
            if not comment_author:
                continue
            comment_fqid = comment_data.get("id") or f"{comment_author_fqid}/commented/{uuid.uuid4().hex}"
            if Comment.objects.filter(fqid=comment_fqid).exists():
                continue
            comment_text = comment_data.get("comment") or comment_data.get("content") or ""
            comment_content_type = comment_data.get("contentType", "text/plain")
            try:
                Comment.objects.create(
                    fqid=comment_fqid,
                    author=comment_author,
                    entry=entry,
                    content=comment_text,
                    content_type=comment_content_type,
                )
            except Exception as e:
                logger.warning(f"Could not store embedded comment {comment_fqid}: {e}")


def author_profile_page(request, author_id):
    '''
    profile page 
    '''
    author = get_object_or_404(Author, id=author_id)
    is_owner = request.user.is_authenticated and author.user_id == request.user.id
    liked_entry_ids = []
    #Create entries for github activity
    if author.github:
        import_github_activity_for_author(author, limit=5, throttle_minutes=10)
    is_friend = False
    if request.user.is_authenticated and hasattr(request.user, 'author_profile'):
        current_author = request.user.author_profile
        #check if mutual
        follows_them = FollowRequest.objects.filter(
            actor=current_author, object=author, status=FollowRequest.Status.ACCEPTED
        ).exists()
        they_follow_us = FollowRequest.objects.filter(
            actor=author, object=current_author, status=FollowRequest.Status.ACCEPTED
        ).exists()
        is_friend = follows_them and they_follow_us

        liked_entry_ids = list(EntryLike.objects.filter(
            author=current_author,
            entry__author=author
        ).values_list('entry_id', flat=True))


    if is_owner:
        entries = (
            author.entries
            .exclude(visibility=EntryVisibility.DELETED)
            .annotate(like_count=Count('likes'))
            .order_by("-published_at")
        )
    else:
        if is_friend:
            # friends see public & friends-only
            entries = author.entries.filter(
                Q(visibility=EntryVisibility.PUBLIC) |
                Q(visibility=EntryVisibility.FRIENDS_ONLY)
            ).exclude(visibility=EntryVisibility.DELETED).annotate(like_count=Count('likes')).order_by("-published_at")
        else:
            # only see public
            entries = author.entries.filter(
                visibility=EntryVisibility.PUBLIC
            ).exclude(visibility=EntryVisibility.DELETED).annotate(like_count=Count('likes')).order_by("-published_at")

    follow_status = None
    if request.user.is_authenticated and not is_owner:
        if hasattr(request.user, 'author_profile'):
            current_author = request.user.author_profile

            # For remote authors, avoid syncing a brand-new follow immediately.
            # This prevents a fresh re-follow from jumping straight back to ACCEPTED
            # before the remote node has processed the unfollow/refollow sequence.
            if not author.is_local:
                pending = FollowRequest.objects.filter(
                    actor=current_author,
                    object=author,
                    status=FollowRequest.Status.PENDING,
                ).first()
                if pending and pending.created_at <= timezone.now() - timedelta(seconds=30):
                    sync_pending_outbound_follows(current_author)

            follow_req = FollowRequest.objects.filter(actor=current_author, object=author).first()
            if follow_req and follow_req.status in {
                FollowRequest.Status.PENDING,
                FollowRequest.Status.ACCEPTED,
            }:
                follow_status = follow_req.status

    return render(
        request,
        "profile.html",
        {
            "author": author,
            "entries": entries,
            "is_owner": is_owner,
            "is_friend": is_friend,
            "follow_request": follow_status,
            "liked_entry_ids": liked_entry_ids,
        },
    )

def entry_detail_page(request, author_id, serial):
    """
    Public detail page for a single post.
    No login required for PUBLIC / UNLISTED posts.
    FRIENDS_ONLY requires mutual follow.
    """
    author = get_object_or_404(Author, id=author_id)
    entry = get_object_or_404(
        Entry.objects.annotate(like_count=Count('likes')),
        author=author, serial=serial,
    )

    
    if entry.visibility == EntryVisibility.DELETED:
        from django.http import Http404
        raise Http404
    
    can_comment = False
    is_owner = False
    current_author = None

    if request.user.is_authenticated and hasattr(request.user, "author_profile"):
        current_author = request.user.author_profile

    if entry.visibility == EntryVisibility.FRIENDS_ONLY:
        if not request.user.is_authenticated:
            return HttpResponseForbidden("You must be logged in to view this post.")
        if not hasattr(request.user, 'author_profile'):
            return HttpResponseForbidden("You do not have permission to view this post.")

        is_owner = author.user_id == request.user.id

        if not is_owner:
            follows_them = FollowRequest.objects.filter(
                actor=current_author, object=author, status=FollowRequest.Status.ACCEPTED
            ).exists()
            they_follow_us = FollowRequest.objects.filter(
                actor=author, object=current_author, status=FollowRequest.Status.ACCEPTED
            ).exists()
            if not (follows_them and they_follow_us):
                return HttpResponseForbidden("You do not have permission to view this post.")
        can_comment = True

    elif entry.visibility in [EntryVisibility.PUBLIC, EntryVisibility.UNLISTED]:
            can_comment = request.user.is_authenticated and hasattr(request.user, "author_profile")

    if request.method == "POST":
        if not current_author:
            return HttpResponseForbidden("Authentication required.")

        action = request.POST.get("action")

        if action == "delete_comment":
            comment_id = request.POST.get("comment_id")
            comment = get_object_or_404(
                Comment,
                pk=comment_id,
                entry=entry,
                is_deleted=False,
            )

            if comment.author_id != current_author.id:
                return HttpResponseForbidden("You can only delete your own comments.")

            comment.soft_delete()
            # Deliver comment deletion to remote nodes
            if not entry.author.is_local:
                send_comment_delete_to_remote_author(current_author, comment, entry)
            else:
                deliver_comment_delete_to_remote_followers(comment, entry)
            return redirect(
                reverse("entry-detail-page", kwargs={"author_id": author.id, "serial": entry.serial})
            )

        if action == "create_comment":
            if not can_comment:
                return HttpResponseForbidden("You do not have permission to comment on this post.")

            content = request.POST.get("content", "").strip()
            if content:
                comment_id = uuid.uuid4().hex
                fqid = _api_object_url(
                    f"/api/authors/{current_author.id}/commented/{comment_id}",
                    request=request,
                )

                new_comment = Comment.objects.create(
                    fqid=fqid,
                    author=current_author,
                    entry=entry,
                    content=content,
                    content_type=EntryContentType.PLAIN,
                )
                # Deliver comment federation
                if not entry.author.is_local:
                    # Commenting on a remote post — send to the post author's inbox
                    send_comment_to_remote_author(current_author, new_comment, entry)
                else:
                    # Commenting on a local post — fan out to remote followers of the post author
                    deliver_comment_to_remote_followers(new_comment, entry)

            return redirect(
                reverse("entry-detail-page", kwargs={"author_id": author.id, "serial": entry.serial})
            )

    comments = (
        entry.comments
        .filter(is_deleted=False)
        .select_related("author")
        .order_by("-created_at")
    )

    liked_comment_ids = []
    if current_author:
        liked_comment_ids = list(CommentLike.objects.filter(
            author=current_author,
            comment__in=comments
        ).values_list('comment_id', flat=True))

    back_url = request.GET.get("next")
    if not back_url or not url_has_allowed_host_and_scheme(
        url=back_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        back_url = reverse("public-author-profile-page", kwargs={"author_id": author.id})

    is_liked = False
    if current_author:
        is_liked = EntryLike.objects.filter(
            entry=entry,
            author=current_author,
        ).exists()

    return render(request, "social/post_detail.html", {
        "entry": entry,
        "author": author,
        "back_url": back_url,
        "is_liked": is_liked,
        "can_comment": can_comment,
        "comments": comments,
        "current_author": current_author,
        "liked_comment_ids": liked_comment_ids,
    })


@login_required
def author_profile_edit_page(request, author_id):
    '''
    this function is for editing the profile
    '''
    author = get_object_or_404(Author, id=author_id)

    if author.user_id != request.user.id:
        return HttpResponseForbidden("You can only edit your own profile!")

    if request.method == "POST":
        form = AuthorProfileForm(request.POST, request.FILES, instance=author)
        if form.is_valid():
            profile = form.save(commit=False)
            uploaded = form.cleaned_data.get("upload_image")
            if uploaded:
                hosted = HostedImage.objects.create(
                    uploader=author,
                    file=uploaded,
                    content_type=uploaded.content_type,
                )
                profile.profile_image = request.build_absolute_uri(hosted.file.url)
            profile.save()
            return redirect(reverse("public-author-profile-page", kwargs={"author_id": author.id}))
    else:
        form = AuthorProfileForm(instance=author)

    return render(
        request,
        "profile_edit.html",
        {
            "author": author,
            "form": form,
        },
    )


@login_required
def author_post_create_page(request, author_id):
    '''
    the post creation page
    '''
    author = get_object_or_404(Author, id=author_id)

    if author.user_id != request.user.id:
        return HttpResponseForbidden("You can only create posts for your own profile!")

    next_url = request.GET.get("next")
    if not next_url or not url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = reverse("public-author-profile-page", kwargs={"author_id": author.id})

    if request.method == "POST":
        form = EntryCreateForm(request.POST, request.FILES)
        if form.is_valid():
            entry = form.save(commit=False)
            serial = uuid.uuid4().hex
            entry.serial = serial
            entry.author = author
            entry.fqid = _api_object_url(f"/api/authors/{author.id}/posts/{serial}", request=request)

            uploaded = form.cleaned_data.get("attach_image")
            if uploaded:
                hosted = HostedImage.objects.create(
                    uploader=author,
                    file=uploaded,
                    content_type=uploaded.content_type,
                )
                entry.image = request.build_absolute_uri(hosted.file.url)

            entry.save()
            #Remote followers
            deliver_entry_to_remote_followers(entry)
            return redirect(reverse("public-author-profile-page", kwargs={"author_id": author.id}))
    else:
        form = EntryCreateForm()

    return render(
        request,
        "post_create.html",
        {
            "author": author,
            "form": form,
            "back_url": next_url,
        },
    )


@login_required
def author_post_edit_page(request, author_id, serial):
    '''
    the post edit page
    '''
    author = get_object_or_404(Author, id=author_id)

    if author.user_id != request.user.id:
        return HttpResponseForbidden("You can only edit posts for your own profile!")

    entry = get_object_or_404(Entry, author=author, serial=serial)

    if request.method == "POST":
        form = EntryCreateForm(request.POST, request.FILES, instance=entry)
        if form.is_valid():
            updated_entry = form.save(commit=False)
            uploaded = form.cleaned_data.get("attach_image")
            if uploaded:
                hosted = HostedImage.objects.create(
                    uploader=author,
                    file=uploaded,
                    content_type=uploaded.content_type,
                )
                updated_entry.image = request.build_absolute_uri(hosted.file.url)
            elif request.POST.get('remove_image') == '1':
                updated_entry.image = ''
            updated_entry.save()
            # Use updated_entry (not stale entry) so the correct image URL is sent
            deliver_entry_to_remote_followers(updated_entry)
            return redirect(reverse("public-author-profile-page", kwargs={"author_id": author.id}))
    else:
        form = EntryCreateForm(instance=entry)

    return render(
        request,
        "post_edit.html",
        {
            "author": author,
            "entry": entry,
            "form": form,
        },
    )


@login_required
def author_delete_page(request, author_id, serial):
    '''
    delete entries
    '''
    author = get_object_or_404(Author, id=author_id)

    if author.user_id != request.user.id:
        return HttpResponseForbidden("You can only delete posts for your own profile!")

    entry = get_object_or_404(Entry, author=author, serial=serial)

    if request.method == "POST":
        entry.soft_delete() # in node management deleted entries are local and preserved in db
        deliver_entry_to_remote_followers(entry)
        return redirect(reverse("public-author-profile-page", kwargs={"author_id": author.id}))

    return render(
        request,
        "post_delete.html",
        {
            "entry": entry,
        },
    )

@login_required
def follow_author(request, author_id):
    if request.method == "POST":
        target_author = get_object_or_404(Author, id=author_id)
        current_author = request.user.author_profile

        if current_author.id != target_author.id:
            existing = FollowRequest.objects.filter(actor=current_author, object=target_author).first()

            if existing:
                if existing.status == FollowRequest.Status.ACCEPTED:
                    # Already following — nothing to do
                    pass
                elif existing.status == FollowRequest.Status.PENDING:
                    # Re-send for remote authors in case delivery failed
                    if not target_author.is_local:
                        send_follow_to_remote_author(current_author, target_author)
                elif existing.status == FollowRequest.Status.REJECTED:
                    base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
                    _reopen_follow_request(
                        existing,
                        fqid=f"{base}/api/authors/{target_author.id}/followers/{current_author.id}",
                        summary=f"{current_author.display_name} wants to follow {target_author.display_name}",
                    )
                    if not target_author.is_local:
                        send_follow_to_remote_author(current_author, target_author)

            if not existing:
                base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
                fqid = f"{base}/api/authors/{target_author.id}/followers/{current_author.id}"
                initial_status = FollowRequest.Status.ACCEPTED if not target_author.is_local else FollowRequest.Status.PENDING
                FollowRequest.objects.create(
                    fqid=fqid,
                    actor=current_author,
                    object=target_author,
                    msg_summary=f"{current_author.display_name} wants to follow {target_author.display_name}",
                    status=initial_status,
                )
                if not target_author.is_local:
                    send_follow_to_remote_author(current_author, target_author)

    return redirect(reverse("public-author-profile-page", kwargs={"author_id": author_id}))

@login_required
@require_POST
def follow_remote_author(request, author_id):
    current_author = request.user.author_profile

    remote_author_id = request.POST.get("remote_author_id")
    remote_author_display_name = request.POST.get("remote_author_display_name", "")

    if not remote_author_id:
        return JsonResponse({"detail": "remote_author_id is required."}, status=400)

    remote_author = get_or_create_remote_author({
        "id": remote_author_id,
        "displayName": remote_author_display_name,
    })

    if not remote_author:
        return JsonResponse({"detail": "Could not create remote author."}, status=400)

    if current_author.id == remote_author.id:
        return JsonResponse({"detail": "You cannot follow yourself."}, status=400)

    existing = FollowRequest.objects.filter(
        actor=current_author,
        object=remote_author,
    ).first()

    if existing:
        if existing.status == FollowRequest.Status.ACCEPTED:
            return JsonResponse({"detail": "Already following."}, status=200)
        elif existing.status == FollowRequest.Status.PENDING:
            # Auto-accept and re-send in case it wasn't delivered
            existing.status = FollowRequest.Status.ACCEPTED
            existing.save(update_fields=["status"])
            sent = send_follow_to_remote_author(current_author, remote_author)
            return JsonResponse({"detail": "Follow re-sent." if sent else "Follow exists but could not reach remote."}, status=200)
        elif existing.status == FollowRequest.Status.REJECTED:
            base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
            _reopen_follow_request(
                existing,
                fqid=f"{base}/api/authors/{remote_author.id}/followers/{current_author.id}",
                summary=f"{current_author.display_name} wants to follow {remote_author.display_name}",
            )
            existing.status = FollowRequest.Status.ACCEPTED
            existing.save(update_fields=["status"])
            sent = send_follow_to_remote_author(current_author, remote_author)
            if not sent:
                return JsonResponse({"detail": "Follow request not sent."}, status=202)
            return JsonResponse({"detail": "Follow request sent."}, status=201)

    base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
    fqid = f"{base}/api/authors/{remote_author.id}/followers/{current_author.id}"

    follow_request = FollowRequest.objects.create(
        fqid=fqid,
        actor=current_author,
        object=remote_author,
        msg_summary=f"{current_author.display_name} wants to follow {remote_author.display_name}",
        status=FollowRequest.Status.ACCEPTED,
    )

    sent = send_follow_to_remote_author(current_author, remote_author)

    if not sent:
        return JsonResponse({"detail": "Follow request saved but could not reach remote node."}, status=202)

    return JsonResponse({"detail": "Follow request sent."}, status=201)

@login_required
def unfollow_author(request, author_id):
    if request.method == "POST":
        target_author = get_object_or_404(Author, id=author_id)
        current_author = request.user.author_profile

        if current_author.id != target_author.id:
            follow_request = FollowRequest.objects.filter(actor=current_author, object=target_author).first()

            if follow_request:
                #Notify remote node before deleting
                if not target_author.is_local:
                    send_unfollow_to_remote_author(current_author, target_author)
                follow_request.delete()

            
    return redirect(reverse("public-author-profile-page", kwargs={"author_id": author_id}))

@login_required
def follow_requests_page(request, author_id):
    author = get_object_or_404(Author, id=author_id)
    
    if author.user_id != request.user.id:
        return HttpResponseForbidden("You can only view your own follow requests.")
    
    follow_requests = FollowRequest.objects.filter(
        object=author,
        status=FollowRequest.Status.PENDING
    ).order_by('-created_at')
    
    return render(request, "follow_requests.html", {
        "author": author,
        "follow_requests": follow_requests,
    })

@login_required
def handle_follow_request(request, author_id, request_id, action):
    author = get_object_or_404(Author, id=author_id)
    
    if author.user_id != request.user.id:
        return HttpResponseForbidden("Not authorized.")
    
    follow_request = get_object_or_404(FollowRequest, id=request_id, object=author)
    
    if request.method == "POST":
        if action == "accept":
            follow_request.status = FollowRequest.Status.ACCEPTED
            follow_request.save()
            # Notify remote node that we accepted their follow
            if not follow_request.actor.is_local:
                send_accept_to_remote_author(author, follow_request.actor)
        elif action == "reject":
            follow_request.status = FollowRequest.Status.REJECTED
            follow_request.save()
            # Notify remote actor so their button shows 'Follow' again
            if not follow_request.actor.is_local:
                send_reject_to_remote_author(author, follow_request.actor)

    return redirect(reverse("follow-requests-page", kwargs={"author_id": author_id}))

@login_required
def stream_page(request):
    current_author = request.user.author_profile

    #For the authors current user follows
    following_ids = list(FollowRequest.objects.filter(actor=current_author, status=FollowRequest.Status.ACCEPTED).values_list('object_id', flat=True))

    #Authors that follow each other back - Friends
    mutual_friends_ids = list(FollowRequest.objects.filter(actor__in=following_ids, object=current_author, status=FollowRequest.Status.ACCEPTED).values_list('actor_id', flat=True))

    #Ignore entries from inactive or unapproved remote nodes
    blocked_hosts = set(Node.objects.filter(
        Q(is_active=False) | Q(is_approved=False)
    ).values_list('host', flat=True))

    #Prevent several trips to DB using Q for when our number of entries increases
    entries = Entry.objects.filter(
        Q(visibility=EntryVisibility.PUBLIC) |
        Q(visibility=EntryVisibility.UNLISTED, author__id__in=following_ids) |
        Q(visibility=EntryVisibility.FRIENDS_ONLY, author_id__in=mutual_friends_ids)
    ).exclude(
        author__is_local=False,
        author__host__in=blocked_hosts
    ).annotate(like_count=Count('likes')).order_by('-published_at')

    liked_entry_ids = list(
        EntryLike.objects.filter(author=current_author)
        .values_list('entry_id', flat=True)
    )

    return render(request, "stream.html", {
        "entries": entries,
        "current_author": current_author,
        "liked_entry_ids": liked_entry_ids,
    })

class ImageUploadView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, *args, **kwargs):
        if "image" not in request.FILES:
            return Response({"detail": "Missing file field 'image'."}, status=status.HTTP_400_BAD_REQUEST)
        
        uploaded = request.FILES["image"]
        if not uploaded.content_type.startswith("image/"):
            return Response({"detail": "Invalid content type."}, status=status.HTTP_400_BAD_REQUEST)
        
        if uploaded.size > 5 * 1024 * 1024:
            return Response({"detail": "File too large. Max size is 5MB."}, status=status.HTTP_400_BAD_REQUEST)
        
        if not hasattr(request.user, "author_profile"):
            return Response({"detail": "No author profile found for the user."}, status=status.HTTP_400_BAD_REQUEST)
            
        hosted_image = HostedImage.objects.create(
            uploader=request.user.author_profile,
            file=uploaded,
            content_type=uploaded.content_type
        )
        
        serializer = HostedImageSerializer(hosted_image, context={"request": request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)

@login_required
def author_search_page(request):
    """
    Search page to find local authors by display name.
    """
    query = request.GET.get('q', '').strip()
    search_results = []

    if query:
        # We limit the search to local authors only for now
        # Exclude the current user from their own search results
        search_results = Author.objects.filter(
            display_name__icontains=query,
            is_local=True
        ).exclude(id=request.user.author_profile.id)

    if request.method == "POST":
        current_author = request.user.author_profile

        remote_author_id = request.POST.get("remote_author_id", "").strip()
        remote_author_display_name = request.POST.get("remote_author_display_name", "").strip()

        if not remote_author_id:
            messages.error(request, "Remote author URL is required.")
            return redirect("author-search-page")

        remote_author = get_or_create_remote_author({
            "id": remote_author_id,
            "displayName": remote_author_display_name,
        })

        if not remote_author:
            messages.error(request, "Could not create remote author.")
            return redirect("author-search-page")

        if remote_author.fqid == current_author.fqid:
            messages.error(request, "You cannot follow yourself.")
            return redirect("author-search-page")

        existing = FollowRequest.objects.filter(
            actor=current_author,
            object=remote_author,
        ).first()

        if existing:
            if existing.status == FollowRequest.Status.ACCEPTED:
                messages.info(request, "You are already following this author.")
                return redirect("author-search-page")
            elif existing.status == FollowRequest.Status.PENDING:
                existing.status = FollowRequest.Status.ACCEPTED
                existing.save(update_fields=["status"])
                sent = send_follow_to_remote_author(current_author, remote_author)
                name = remote_author.display_name or remote_author.fqid
                if sent:
                    messages.success(request, f"Follow request re-sent to {name}")
                else:
                    messages.warning(request, f"Follow request exists but could not reach remote node.")
                return redirect("author-search-page")
            elif existing.status == FollowRequest.Status.REJECTED:
                base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
                _reopen_follow_request(
                    existing,
                    fqid=f"{base}/api/authors/{remote_author.id}/followers/{current_author.id}",
                    summary=f"{current_author.display_name} wants to follow {remote_author.display_name}",
                )
                existing.status = FollowRequest.Status.ACCEPTED
                existing.save(update_fields=["status"])
                sent = send_follow_to_remote_author(current_author, remote_author)
                if not sent:
                    messages.warning(request, "Follow request saved but could not reach remote node. It will sync when they accept.")
                else:
                    name = remote_author.display_name or remote_author.fqid
                    messages.success(request, f"Follow request sent to {name}")
                return redirect("author-search-page")

        base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
        fqid = f"{base}/api/authors/{remote_author.id}/followers/{current_author.id}"

        follow_request = FollowRequest.objects.create(
            fqid=fqid,
            actor=current_author,
            object=remote_author,
            msg_summary=f"{current_author.display_name} wants to follow {remote_author.display_name}",
            status=FollowRequest.Status.ACCEPTED,
        )

        sent = send_follow_to_remote_author(current_author, remote_author)

        if not sent:
            messages.warning(request, f"Follow request saved but could not reach remote node. It will sync when they accept.")
        else:
            name = remote_author.display_name or remote_author.fqid
            messages.success(request, f"Follow request sent to {name}")
        return redirect("author-search-page")

    return render(request, "search_authors.html", {
        "query": query,
        "search_results": search_results,
    })


@login_required
def public_entries_page(request):
    """
    Browse all public entries from all authors (local and received in inbox).
    This includes:
    - All local public entries
    - All public entries received in any inbox (when federation is implemented)
    """
    current_author = request.user.author_profile
    
    # For now, show all local public entries
    entries = Entry.objects.filter(
        visibility=EntryVisibility.PUBLIC
    ).exclude(
        visibility=EntryVisibility.DELETED
    ).order_by('-published_at')
    
    return render(request, "public_entries.html", {
        "entries": entries,
        "current_author": current_author,
    })
@login_required
def followers_list_view(request):
    current_author = getattr(request.user, "author_profile", None)
    if not current_author:
        return HttpResponseForbidden("You must have an author profile.")
    
    authors = get_followers(current_author)
    return render(request, "social/relationship_list.html", {
        "author": current_author,
        "authors": authors,
        "page_title": "Followers"
    })

@login_required
def following_list_view(request):
    current_author = getattr(request.user, "author_profile", None)
    if not current_author:
        return HttpResponseForbidden("You must have an author profile.")

    # Auto-sync pending remote follows by polling the remote's followers endpoint
    sync_pending_outbound_follows(current_author)

    authors = get_following(current_author)
    return render(request, "social/relationship_list.html", {
        "author": current_author,
        "authors": authors,
        "page_title": "Following"
    })

@login_required
def friends_list_view(request):
    current_author = getattr(request.user, "author_profile", None)
    if not current_author:
        return HttpResponseForbidden("You must have an author profile.")
        
    authors = get_friends(current_author)
    return render(request, "social/relationship_list.html", {
        "author": current_author,
        "authors": authors,
        "page_title": "Friends"
    })

@login_required
def image_upload_page(request):
    """
    Dedicated view for uploading images.
    Returns a markdown snippet to the user upon success.
    """
    if request.method == 'POST':
        form = ImageUploadForm(request.POST, request.FILES)
        if form.is_valid():
            hosted_image = form.save(commit=False)
            hosted_image.uploader = request.user.author_profile
            # Grab content type from the uploaded file
            hosted_image.content_type = getattr(hosted_image.file.file, 'content_type', '')
            hosted_image.save()
            
            image_url = request.build_absolute_uri(hosted_image.file.url)
            markdown_snippet = f"![image]({image_url})"
            
            return render(request, "social/image_upload.html", {
                "form": form,
                "success": True,
                "markdown_snippet": markdown_snippet
            })
    else:
        form = ImageUploadForm()
        
    return render(request, "social/image_upload.html", {"form": form})

@login_required
def my_images_page(request):
    """
    View for the author to see all their uploaded images and get markdown snippets.
    """
    images = HostedImage.objects.filter(uploader=request.user.author_profile).order_by('-created_at')
    
    # Pre-calculate absolute URLs
    image_data = []
    for image in images:
        abs_url = request.build_absolute_uri(image.file.url)
        image_data.append({
            'url': abs_url,
            'markdown': f"![image]({abs_url})"
        })
        
    return render(request, "social/my_images.html", {"images": image_data})

@login_required
def like_entry(request, author_id, serial):
    """
    Like an entry, then redirect back to wherever the user came from.
    """
    if request.method == "POST":
        entry = get_object_or_404(Entry, author_id=author_id, serial=serial)
        current_author = request.user.author_profile

        if not EntryLike.objects.filter(entry=entry, author=current_author).exists():
            like_id = uuid.uuid4().hex
            fqid = _api_object_url(f"/api/authors/{current_author.id}/liked/{like_id}", request=request)
            new_like = EntryLike.objects.create(fqid=fqid, entry=entry, author=current_author)
            # Deliver like federation
            if not entry.author.is_local:
                # Liking a remote post: send to the post author's inbox
                send_like_to_remote_author(current_author, entry)
            else:
                # Liking a local post: fan out to remote followers of the post author
                deliver_like_to_remote_followers(new_like, entry)

    return redirect(request.META.get('HTTP_REFERER') or reverse('public-author-profile-page', kwargs={'author_id': author_id}))

@login_required
def unlike_entry(request, author_id, serial):
    if request.method == "POST":
        entry = get_object_or_404(Entry, author_id=author_id, serial=serial)
        current_author = request.user.author_profile
        
        # Add fan-out call for local posts
        if entry.author.is_local:
            deliver_unlike_to_remote_followers(entry.author, entry.fqid, current_author.fqid)
        else:
            send_unlike_to_remote_author(current_author, entry)

        EntryLike.objects.filter(entry=entry, author=current_author).delete()

    return redirect(request.META.get('HTTP_REFERER') or reverse('public-author-profile-page', kwargs={'author_id': author_id}))

@login_required
def like_comment(request, author_id, serial, comment_pk):
    """
    Like a comment, then redirect back to wherever the user came from.
    """
    if request.method == "POST":
        entry = get_object_or_404(Entry, author_id=author_id, serial=serial)
        comment = get_object_or_404(Comment, entry=entry, pk=comment_pk, is_deleted=False)
        current_author = request.user.author_profile

        if entry.visibility == EntryVisibility.DELETED:
            raise Http404("Entry has been deleted")
        
        if not CommentLike.objects.filter(comment=comment, author=current_author).exists():
            like_id = uuid.uuid4().hex
            fqid = _api_object_url(f"/api/authors/{current_author.id}/liked/{like_id}", request=request)
            new_comment_like = CommentLike.objects.create(fqid=fqid, comment=comment, author=current_author)
            # Deliver comment like federation
            if not comment.entry.author.is_local:
                send_comment_like_to_remote_author(current_author, new_comment_like, comment)
            else:
                deliver_comment_like_to_remote_followers(new_comment_like, comment)

    return redirect(request.META.get('HTTP_REFERER') or reverse('entry-detail-page', kwargs={'author_id': author_id, 'serial': serial}))

@login_required
def unlike_comment(request, author_id, serial, comment_pk):
    if request.method == "POST":
        entry = get_object_or_404(Entry, author_id=author_id, serial=serial)
        comment = get_object_or_404(Comment, entry=entry, pk=comment_pk, is_deleted=False)
        current_author = request.user.author_profile
        
        # If the post is on a remote author's node, notify them directly.
        # If the post is local, fan out the unlike to remote followers.
        if not entry.author.is_local:
            send_comment_unlike_to_remote_author(current_author, comment)
        else:
            deliver_unlike_to_remote_followers(entry.author, comment.fqid, current_author.fqid)

        CommentLike.objects.filter(comment=comment, author=current_author).delete()

    return redirect(request.META.get('HTTP_REFERER') or reverse('entry-detail-page', kwargs={'author_id': author_id, 'serial': serial}))

@login_required
def node_list_view(request):
    if not request.user.is_staff:
        return HttpResponseForbidden("Admin access required.")
    nodes = Node.objects.all().order_by('display_name')
    return render(request, 'social/nodes/node_list.html', {'nodes': nodes})

@login_required
def node_create_view(request):
    if not request.user.is_staff:
        return HttpResponseForbidden("Admin access required.")
    if request.method == 'POST':
        form = NodeForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('node-list')
    else:
        form = NodeForm()
    return render(request, 'social/nodes/node_form.html', {'form': form, 'action': 'Add'})

@login_required
def node_edit_view(request, node_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Admin access required.")
    node = get_object_or_404(Node, id=node_id)
    if request.method == 'POST':
        form = NodeForm(request.POST, instance=node)
        if form.is_valid():
            form.save()
            return redirect('node-list')
    else:
        form = NodeForm(instance=node)
    return render(request, 'social/nodes/node_form.html', {'form': form, 'action': 'Edit', 'node': node})

@login_required
def node_delete_view(request, node_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Admin access required.")
    node = get_object_or_404(Node, id=node_id)
    if request.method == 'POST':
        node.delete()
        return redirect('node-list')
    return render(request, 'social/nodes/node_confirm_delete.html', {'node': node})

def proxy_author_profile_image(request, author_id):
    """
    Fetch the remote author's profile image and proxy it to circumvent CORS and Basic Auth.
    """
    from django.shortcuts import get_object_or_404
    from django.http import HttpResponseRedirect, HttpResponse, Http404
    from social.models import Author
    from social.utils.network import make_authenticated_request
    
    author = get_object_or_404(Author, id=author_id)
    if not author.profile_image:
        raise Http404("No profile image")
        
    if author.is_local:
        return HttpResponseRedirect(author.profile_image)
        
    response = make_authenticated_request('GET', author.profile_image, stream=True)
    if response.status_code == 200 and response.headers.get('Content-Type', '').startswith('image/'):
        return HttpResponse(
            response.content,
            content_type=response.headers.get('Content-Type')
        )
    else:
        raise Http404("Could not fetch remote image")
