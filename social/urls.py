from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("authors", views.AuthorViewSet, basename="author")

urlpatterns = [
    path("", include(router.urls)),
    
    # Proxy Author Profile Image
    path(
        "authors/<uuid:author_id>/profile-image/",
        views.proxy_author_profile_image,
        name="proxy-author-profile-image",
    ),
    
    # Hosted Images
    path(
        "images/",
        views.ImageUploadView.as_view(),
        name="image-upload",
    ),
    path(
        "images/upload/",
        views.image_upload_page,
        name="image-upload-page",
    ),
    path(
        "images/mine/",
        views.my_images_page,
        name="my-images-page",
    ),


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
        views.EntryLikeViewSet.as_view({"get": "list", "post": "create", "delete": "destroy"}),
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
        "authors/<uuid:author_id>/followers/<path:follower_id>/",
        views.FollowersViewSet.as_view({"get": "retrieve", "put": "update", "delete": "destroy"}),
        name="follower-detail",
    ),
    
    # Following
    path(
        "authors/<uuid:author_id>/following/",
        views.FollowingViewSet.as_view({"get": "list"}),
        name="following-list",
    ),
    path(
        "authors/<uuid:author_id>/following/<path:following_fqid>/",
        views.FollowingViewSet.as_view({"get": "retrieve", "put": "update", "delete": "destroy"}),
        name="following-detail",
    ),
    
    # Follow requests
    path(
        "authors/<uuid:author_id>/follow_requests/",
        views.FollowRequestViewSet.as_view({"get": "list", "post": "create"}),
        name="follow-request-list",
    ),
    path(
        "authors/<uuid:author_id>/follow_requests/<uuid:id>/",
        views.FollowRequestViewSet.as_view({"get": "retrieve", "delete": "destroy"}),
        name="follow-request-detail",
    ),
    path(
        "authors/<uuid:author_id>/follow_requests/<uuid:id>/accept/",
        views.FollowRequestViewSet.as_view({"post": "accept"}),
        name="follow-request-accept",
    ),
    path(
        "authors/<uuid:author_id>/follow_requests/<uuid:id>/reject/",
        views.FollowRequestViewSet.as_view({"post": "reject"}),
        name="follow-request-reject",
    ),
    path(
        "authors/<uuid:author_id>/follow/", views.follow_author, name="follow-author"
    ),

    path(
        "authors/<uuid:author_id>/follow-remote/",
        views.follow_remote_author,
        name="follow-remote-author",
    ),
    
    # Liked (posts the author has liked)
    path(
        "authors/<uuid:author_id>/liked/",
        views.LikedViewSet.as_view({"get": "list"}),
        name="liked-list",
    ),
    # Comments Liked (comments the user has liked)
    path(
        'authors/<uuid:author_id>/posts/<str:serial>/comments/<int:comment_pk>/like/',
        views.like_comment,
        name='like-comment'
    ),
    
    path(
        'authors/<uuid:author_id>/posts/<str:serial>/comments/<int:comment_pk>/unlike/',
        views.unlike_comment,
        name='unlike-comment'
    ),

    #Remote inbox
    path(
        "authors/<uuid:author_id>/inbox/",
        views.InboxView.as_view(),
        name="inbox",
    ),
    path(
        "authors/<uuid:author_id>/inbox",
        views.InboxView.as_view(),
    ),

    # Node management
    path("nodes/", views.node_list_view, name="node-list"),
    path("nodes/add/", views.node_create_view, name="node-create"),
    path("nodes/<uuid:node_id>/edit/", views.node_edit_view, name="node-edit"),
    path("nodes/<uuid:node_id>/delete/", views.node_delete_view, name="node-delete"),
]
