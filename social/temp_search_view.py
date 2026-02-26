from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import Author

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

    return render(request, "search_authors.html", {
        "query": query,
        "search_results": search_results,
    })
