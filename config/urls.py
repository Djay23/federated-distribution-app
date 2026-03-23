"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path, include
from django.views.generic import RedirectView
from social.views import (
    author_profile_page,
    author_profile_edit_page,
    author_post_create_page,
    author_post_edit_page,
    author_delete_page,
    entry_detail_page,
    like_entry,
    unlike_entry,
    follow_requests_page,
    handle_follow_request,
    follow_author,
    unfollow_author,
    stream_page,
    author_search_page,
    public_entries_page,
    followers_list_view,
    following_list_view,
    friends_list_view,
)

urlpatterns = [
    path('', RedirectView.as_view(url='/login/'), name='root'),
    path('admin/', admin.site.urls),
    path('authors/<uuid:author_id>/', author_profile_page, name='public-author-profile-page'),
    path('authors/<uuid:author_id>/edit/', author_profile_edit_page, name='public-author-profile-edit-page'),
    path('authors/<uuid:author_id>/posts/new/', author_post_create_page, name='public-author-post-create-page'),
    path('authors/<uuid:author_id>/posts/<str:serial>/edit/', author_post_edit_page, name='public-author-post-edit-page'),
    path('authors/<uuid:author_id>/posts/<str:serial>/delete/', author_delete_page, name='public-author-post-delete-page'),
    path('authors/<uuid:author_id>/posts/<str:serial>/like/', like_entry, name='like-entry'),
    path('authors/<uuid:author_id>/posts/<str:serial>/unlike/', unlike_entry, name='unlike-entry'),
    path('authors/<uuid:author_id>/posts/<str:serial>/', entry_detail_page, name='entry-detail-page'),
    path('api/', include('social.urls')),
    path('', include('authentication.urls')),
    path('accounts/', include('django.contrib.auth.urls')),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
    path(
        'authors/<uuid:author_id>/follow/', follow_author, name='follow-author'
    ),
    path(
        'authors/<uuid:author_id>/unfollow/', unfollow_author, name='unfollow-author'
    ),
    path(
        'authors/<uuid:author_id>/follow-requests/', follow_requests_page, name='follow-requests-page'
    ),
    path(
        'authors/<uuid:author_id>/follow-requests/<uuid:request_id>/<str:action>/', handle_follow_request, name='handle-follow-request'
    ),
    path(
        'stream/', stream_page, name='stream-page'
    ),
    path(
        'authors/search/', author_search_page, name='author-search-page'
    ),
    path(
        'public/', public_entries_page, name='public-entries-page'
    ),

    path('profile/followers/', followers_list_view, name='profile_followers'),
    path('profile/following/', following_list_view, name='profile_following'),
    path('profile/friends/', friends_list_view, name='profile_friends'),
]

from django.conf import settings
from django.conf.urls.static import static

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
