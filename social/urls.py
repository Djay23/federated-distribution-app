from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"authors", views.AuthorViewSet, basename="author")

urlpatterns = [
    #this is html page
    path(
        "authors/<uuid:author_id>/",
        views.author_profile_page,
        name="author-profile-page"
    ),

    path(
        "authors/<uuid:author_id>/",
        views.author_delete_page,
        name="author-delete-page"
    ),

    path("", include(router.urls)),
    
    # Entry endpoints (nested under authors)
    path(
        "authors/<uuid:author_id>/posts/",
        views.EntryViewSet.as_view({"get": "list", "post": "create"}),
        name="entry-list",
    ),
    path(
        "authors/<uuid:author_id>/posts/<str:serial>/",
        views.EntryViewSet.as_view({
            "get": "retrieve",
            "put": "update",
            "patch": "partial_update",
            "delete": "destroy",
        }),
        name="entry-detail",
    ),
    
    # Entry likes
    path(
        "authors/<uuid:author_id>/posts/<str:entry_serial>/likes/",
        views.EntryLikeViewSet.as_view({"get": "list", "post": "create"}),
        name="entry-like-list",
    ),
    
    # Comments
    path(
        "authors/<uuid:author_id>/posts/<str:entry_serial>/comments/",
        views.CommentViewSet.as_view({"get": "list", "post": "create"}),
        name="comment-list",
    ),
    path(
        "authors/<uuid:author_id>/posts/<str:entry_serial>/comments/<int:pk>/",
        views.CommentViewSet.as_view({
            "get": "retrieve",
            "put": "update",
            "patch": "partial_update",
            "delete": "destroy",
        }),
        name="comment-detail",
    ),
    
    # Followers
    path(
        "authors/<uuid:author_id>/followers/",
        views.FollowersViewSet.as_view({"get": "list"}),
        name="followers-list",
    ),
    path(
        "authors/<uuid:author_id>/followers/<uuid:follower_id>/",
        views.FollowersViewSet.as_view({"get": "retrieve", "delete": "destroy"}),
        name="follower-detail",
    ),
    
    # Follow requests (inbox style)
    path(
        "authors/<uuid:author_id>/inbox/follow-requests/",
        views.FollowRequestViewSet.as_view({"get": "list", "post": "create"}),
        name="follow-request-list",
    ),
    path(
        "authors/<uuid:author_id>/inbox/follow-requests/<uuid:id>/",
        views.FollowRequestViewSet.as_view({"get": "retrieve", "delete": "destroy"}),
        name="follow-request-detail",
    ),
    path(
        "authors/<uuid:author_id>/inbox/follow-requests/<uuid:id>/accept/",
        views.FollowRequestViewSet.as_view({"post": "accept"}),
        name="follow-request-accept",
    ),
    path(
        "authors/<uuid:author_id>/inbox/follow-requests/<uuid:id>/reject/",
        views.FollowRequestViewSet.as_view({"post": "reject"}),
        name="follow-request-reject",
    ),
    
    # Liked (posts the author has liked)
    path(
        "authors/<uuid:author_id>/liked/",
        views.LikedViewSet.as_view({"get": "list"}),
        name="liked-list",
    ),
]
