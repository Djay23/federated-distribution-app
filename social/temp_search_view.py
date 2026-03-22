from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import Author
from django.contrib import messages
from .federation import get_or_create_remote_author, send_follow_to_remote_author
from .models import FollowRequest
from django.conf import settings
from django.shortcuts import redirect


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

        if existing and existing.status != FollowRequest.Status.REJECTED:
            messages.error(request, "Follow request already exists.")
            return redirect("author-search-page")

        if existing and existing.status == FollowRequest.Status.REJECTED:
            existing.delete()

        base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
        fqid = f"{base}/api/authors/{remote_author.id}/followers/{current_author.id}"

        follow_request = FollowRequest.objects.create(
            fqid=fqid,
            actor=current_author,
            object=remote_author,
            msg_summary=f"{current_author.display_name} wants to follow {remote_author.display_name}",
            status=FollowRequest.Status.PENDING,
        )

        sent = send_follow_to_remote_author(current_author, remote_author)

        if not sent:
            follow_request.delete()
            messages.error(request, "Failed to send follow request to remote node.")
            return redirect("author-search-page")

        messages.success(request, "Follow request sent to remote author.")
        return redirect("author-search-page")

    return render(request, "search_authors.html", {
        "query": query,
        "search_results": search_results,
    })
