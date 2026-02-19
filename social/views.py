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
        pass

    def retrieve(self, request, id=None):
        pass

    def update(self, request, id=None):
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
        pass

    def update(self, request, author_id=None, serial=None):
        pass

    def partial_update(self, request, author_id=None, serial=None):
        pass

    def destroy(self, request, author_id=None, serial=None):
        pass


class EntryLikeViewSet(viewsets.ModelViewSet):
    queryset = EntryLike.objects.all()
    serializer_class = EntryLikeSerializer

    def list(self, request, author_id=None, entry_serial=None):
        pass

    def create(self, request, author_id=None, entry_serial=None):
        pass

    def destroy(self, request, author_id=None, entry_serial=None, pk=None):
        pass


class CommentViewSet(viewsets.ModelViewSet):
    queryset = Comment.objects.filter(is_deleted=False)
    serializer_class = CommentSerializer

    def get_serializer_class(self):
        if self.action in ["create", "update", "partial_update"]:
            return CommentCreateSerializer
        return CommentSerializer

    def list(self, request, author_id=None, entry_serial=None):
        pass

    def create(self, request, author_id=None, entry_serial=None):
        pass

    def retrieve(self, request, author_id=None, entry_serial=None, pk=None):
        pass

    def update(self, request, author_id=None, entry_serial=None, pk=None):
        pass

    def destroy(self, request, author_id=None, entry_serial=None, pk=None):
        pass


class FollowRequestViewSet(viewsets.ModelViewSet):
    queryset = FollowRequest.objects.all()
    serializer_class = FollowRequestSerializer
    lookup_field = "id"

    def list(self, request, author_id=None):
        pass

    def create(self, request, author_id=None):
        pass

    def retrieve(self, request, author_id=None, id=None):
        pass

    @action(detail=True, methods=["post"])
    def accept(self, request, author_id=None, id=None):
        pass

    @action(detail=True, methods=["post"])
    def reject(self, request, author_id=None, id=None):
        pass

    def destroy(self, request, author_id=None, id=None):
        pass


class FollowersViewSet(viewsets.ViewSet):
    def list(self, request, author_id=None):
        pass

    def retrieve(self, request, author_id=None, follower_id=None):
        pass

    def destroy(self, request, author_id=None, follower_id=None):
        pass


class LikedViewSet(viewsets.ViewSet):
    def list(self, request, author_id=None):
        pass


def author_profile_page(request, author_id):
    '''
    profile page 
    '''
    author = get_object_or_404(Author, id=author_id)

    #only show public entries on public profile
    entries = (
        author.entries
        .filter(visibility=EntryVisibility.PUBLIC)
        .order_by("-published_at")
    )

    return render(
        request,
        "profile.html",
        {
            "author": author,
            "entries": entries,
            "is_owner": request.user.is_authenticated and author.user_id == request.user.id,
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