from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.urls import reverse
from django.conf import settings
import uuid

from .models import Author, Entry, EntryLike, Comment, FollowRequest, EntryVisibility
from .forms import AuthorProfileForm, EntryCreateForm
from .serializers import (
    AuthorSerializer,
    EntrySerializer,
    EntryCreateSerializer,
    EntryLikeSerializer,
    CommentSerializer,
    CommentCreateSerializer,
    FollowRequestSerializer,
)


class AuthorViewSet(viewsets.ModelViewSet):
    queryset = Author.objects.filter(is_local=True)
    serializer_class = AuthorSerializer
    lookup_field = "id"

    def list(self, request):
        """
        GET /api/authors/
        
        parameters:
            page (int): Page number (default: 1)
            size (int): Page size
        
        returns:
            {
                "type": "authors",
                "authors": [AuthorObject, ...]
            }
        """
        pass

    def retrieve(self, request, id=None):
        """
        GET /api/authors/{serial}/

        parameters:
            id (str): Author serial ID
        
        returns:
            Author object
        
        """
        #TODO: get author by id
        #TODO: return full author object
        pass

    def update(self, request, id=None):
        """
        PUT /api/authors/{id}/
        
        parameters:
            id (str): Author serial ID
            request body:
                {
                    "displayName": "New Name",
                    "github": "http://github.com/username",
                    "profileImage": "http://example.com/image.jpg"
                }
        
        returns:
            Updated Author object
        """
        #TODO: Verify user is authenticated as this author
        #TODO: Update fields (displayName, github, profileImage)
        #TODO: Save changes
        pass

    def partial_update(self, request, id=None):
        pass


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
        entries = author.entries.order_by("-published_at")

        if not request.user.is_authenticated or author.user_id != request.user.id:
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
        base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
        if base:
            fqid = f"{base}/api/authors/{author.id}/posts/{serial}"
        else:
            fqid = f"authors/{author.id}/posts/{serial}"

        entry = Entry.objects.create(
            author=author,
            fqid=fqid,
            serial=serial,
            **serializer.validated_data,
        )
        return Response(EntrySerializer(entry).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, author_id=None, serial=None):
        """
        GET /api/authors/{author_id}/posts/{serial}/
        
        parameters:
            author_id (str): Author serial id
            serial (str): Entry serial id
        
        returns:
            Entry object
        """
        #TODO: Get author and entry
        #TODO: Check visibility permissions
        pass

    def update(self, request, author_id=None, serial=None):
        """
        PUT /api/authors/{author_id}/posts/{serial}/
        
        parameters:
            author_id (str): Author serial id
            serial (str): Entry serial id
            request body: Updated entry fields
        
        returns:
            Updated Entry object
        """
        #TODO: Get author and entry
        #TODO: Verify user is authenticated as the author
        #TODO: Update post fields
        pass

    def partial_update(self, request, author_id=None, serial=None):
        pass

    def destroy(self, request, author_id=None, serial=None):
        """
        DELETE /api/authors/{author_id}/posts/{serial}/
        
        parameters:
            author_id (str): Author serial id
            serial (str): Entry serial id
        
        returns:
            204 
        """
        #TODO: get author and entry
        #TODO: verify user is authenticated as the author
        #TODO: delete entry
        pass


class EntryLikeViewSet(viewsets.ModelViewSet):
    queryset = EntryLike.objects.all()
    serializer_class = EntryLikeSerializer

    def list(self, request, author_id=None, entry_serial=None):
        """
        GET /api/authors/{author_id}/posts/{entry_serial}/likes/
        
        parameters:
            author_id (str): Author serial id
            entry_serial (str): Entry serial id
            page (int): Page number 
            size (int): Page size 
        
        returns:
            {
                "type": "likes",
                "page_number": 1,
                "size": 50,
                "count": 100,
                "src": [LikeObject, ...]
            }
        """
        #TODO: return paginated likes for entry
        pass

    def create(self, request, author_id=None, entry_serial=None):
        """
        POST /api/authors/{author_id}/posts/{entry_serial}/likes/
        
        parameters:
            author_id (str): Author serial id
            entry_serial (str): Entry serial id
        
        returns:
            Created Like object
        """
        #TODO: Get current user's author
        #TODO: Create like
        pass

    def destroy(self, request, author_id=None, entry_serial=None, pk=None):
        """
        DELETE /api/authors/{author_id}/posts/{entry_serial}/likes/{pk}/
        
        parameters:
            author_id (str): Author serial id
            entry_serial (str): Entry serial id
            pk (int): Like primary key
        
        returns:
            204 
        """
        #TODO: verify user is the liker
        #TODO: delete like
        pass


class CommentViewSet(viewsets.ModelViewSet):
    queryset = Comment.objects.filter(is_deleted=False)
    serializer_class = CommentSerializer

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return CommentCreateSerializer
        return CommentSerializer

    def list(self, request, author_id=None, entry_serial=None):
        """
        GET /api/authors/{author_id}/posts/{entry_serial}/comments/
        
        parameters:
            author_id (str): Author serial id
            entry_serial (str): Entry serial id
            page (int): Page number 
            size (int): Page size 
        
        returns:
            {
                "type": "comments",
                "page_number": 1,
                "size": 5,
                "count": 100,
                "src": [CommentObject, ...]
            }

        """
        #TODO: Return paginated comments for entry
        pass

    def create(self, request, author_id=None, entry_serial=None):
        """
        POST /api/authors/{author_id}/posts/{entry_serial}/comments/
        
        parameters:
            author_id (str): Author serial id
            entry_serial (str): Entry serial id
            request body:
                {
                    "comment": "Comment text",
                    "contentType": "text/markdown"
                }
        
        returns:
            Created Comment object
        """
        #TODO: Get current user's author
        #TODO: Create comment
        pass

    def retrieve(self, request, author_id=None, entry_serial=None, pk=None):
        """
        GET /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/
        
        parameters:
            author_id (str): Author serial id
            entry_serial (str): Entry serial id
            pk (int): Comment primary key
        
        returns:
            Comment object
        """
        #TODO: Get comment by pk
        pass

    def update(self, request, author_id=None, entry_serial=None, pk=None):
        """
        PUT /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/
        
        parameters:
            author_id (str): Author serial id
            entry_serial (str): Entry serial id
            pk (int): Comment primary key
            request body: Updated comment fields
        
        returns:
            Updated Comment object
        """
        #TODO: Verify user is the comment author
        #TODO: Update comment
        pass

    def destroy(self, request, author_id=None, entry_serial=None, pk=None):
        """
        DELETE /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/
        
        parameters:
            author_id (str): Author serial id
            entry_serial (str): Entry serial id
            pk (int): Comment primary key
        
        returns:
            204
        """
        #TODO: Verify user is the comment author
        #TODO: delete comment
        pass


class FollowRequestViewSet(viewsets.ModelViewSet):
    queryset = FollowRequest.objects.all()
    serializer_class = FollowRequestSerializer
    lookup_field = "id"

    def list(self, request, author_id=None):
        """
        GET /api/authors/{author_id}/follow_requests/
        
        parameters:
            author_id (str): Author serial id
        
        returns:
            [FollowRequestObject, ...]
        
        """
        #TODO: verify user is authenticated as this author
        #TODO: return pending follow requests
        pass

    def create(self, request, author_id=None):
        """
        POST /api/authors/{author_id}/follow_requests/
        
        parameters:
            author_id (str): Author serial id - target to follow
        
        returns:
            Created FollowRequest object
        """
        #TODO: Get target author
        #TODO: Get current user's author
        #TODO: Create follow request
        pass

    def retrieve(self, request, author_id=None, id=None):
        """
        GET /api/authors/{author_id}/follow_requests/{id}/
        
        parameters:
            author_id (str): Author serial id
            id (str): Follow request id
        
        returns:
            FollowRequest object
        """
        #TODO: Get follow request by id
        pass

    @action(detail=True, methods=["post"])
    def accept(self, request, author_id=None, id=None):
        """
        POST /api/authors/{author_id}/follow_requests/{id}/accept/
        
        parameters:
            author_id (str): Author serial id
            id (str): Follow request id
        
        returns:
            Success message
        """
        #TODO: Verify user is target author
        #TODO: Accept follow request
        pass

    @action(detail=True, methods=["post"])
    def reject(self, request, author_id=None, id=None):
        """
        POST /api/authors/{author_id}/follow_requests/{id}/reject/
        
        parameters:
            author_id (str): Author serial id
            id (str): Follow request id
        
        returns:
            Success message
        """
        #TODO: Verify user is target author
        #TODO: Reject follow request
        pass

    def destroy(self, request, author_id=None, id=None):
        """
        DELETE /api/authors/{author_id}/follow_requests/{id}/
        
        parameters:
            author_id (str): Author serial id
            id (str): Follow request id
        
        returns:
            204
        """
        #TODO: Verify user is authorized
        #TODO: Delete follow request
        pass


class FollowersViewSet(viewsets.ViewSet):
    def list(self, request, author_id=None):
        """
        GET /api/authors/{author_id}/followers/
        
        parameters:
            author_id (str): Author serial id
            page (int): Page number 
            size (int): Page size 
        
        Returns:
            {
                "type": "followers",
                "followers": [AuthorObject, ...]
            }
        """
        #TODO: Return list of followers
        pass

    def retrieve(self, request, author_id=None, follower_id=None):
        """
        GET /api/authors/{author_id}/followers/{follower_id}/
        
        parameters:
            author_id (str): Author serial id
            follower_id (str): Follower author id
        
        returns:
            Author object if follower, 404 if not
        """
        #TODO: Check if follower relationship exists
        pass

    def destroy(self, request, author_id=None, follower_id=None):
        """
        DELETE /api/authors/{author_id}/followers/{follower_id}/
        
        Parameters:
            author_id (str): Author serial id
            follower_id (str): Follower author id
        
        Returns:
            204
        """
        #TODO: Verify user is authenticated as this author
        #TODO: Remove follower
        pass


class LikedViewSet(viewsets.ViewSet):
    def list(self, request, author_id=None):
        """
        GET /api/authors/{author_id}/liked/
        
        parameters:
            author_id (str): Author serial id
            page (int): Page number 
            size (int): Page size 
        
        returns:
            {
                "type": "likes",
                "page_number": 1,
                "size": 50,
                "count": 100,
                "src": [LikeObject, ...]
            }
        """
        #TODO: Get all likes by this author
        #TODO: Apply pagination
        pass


def author_profile_page(request, author_id):
    '''
    profile page 
    '''
    author = get_object_or_404(Author, id=author_id)
    is_owner = request.user.is_authenticated and author.user_id == request.user.id

    if is_owner:
        entries = (
            author.entries
            .exclude(visibility=EntryVisibility.DELETED)
            .order_by("-published_at")
        )
    else:
        #only show public entries on public profile
        entries = (author.entries.filter(visibility=EntryVisibility.PUBLIC).order_by("-published_at"))

    return render(
        request,
        "profile.html",
        {
            "author": author,
            "entries": entries,
            "is_owner": is_owner,
        },
    )


@login_required
def author_profile_edit_page(request, author_id):
    '''
    this function is for editing the profile
    '''
    author = get_object_or_404(Author, id=author_id)

    if author.user_id != request.user.id:
        return HttpResponseForbidden("You can only edit your own profile!")

    if request.method == "POST":
        form = AuthorProfileForm(request.POST, instance=author)
        if form.is_valid():
            form.save()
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

    #with help from chatgpt
    if request.method == "POST":
        form = EntryCreateForm(request.POST) #wraps submitted form data in django form object
        if form.is_valid(): #checks if passes validators
            entry = form.save(commit=False)
            #set fields that arent in the form
            serial = uuid.uuid4().hex
            base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
            entry.serial = serial
            entry.author = author
            if base:
                entry.fqid = f"{base}/api/authors/{author.id}/posts/{serial}"
            else:
                entry.fqid = f"authors/{author.id}/posts/{serial}"
            entry.save()
            return redirect(reverse("public-author-profile-page", kwargs={"author_id": author.id}))
    else:
        form = EntryCreateForm() #empty form

    return render(
        request,
        "post_create.html",
        {
            "author": author,
            "form": form,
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
        form = EntryCreateForm(request.POST, instance=entry)
        if form.is_valid():
            form.save()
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
        entry.soft_delete() #in node management deleted entries are local and are preserved in db
        return redirect(reverse("public-author-profile-page", kwargs={"author_id": author.id}))

    return render(
        request,
        "post_delete.html",
        {
            "entry": entry,
        },
    )
