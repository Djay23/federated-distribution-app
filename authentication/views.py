from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie

from .forms import RegisterForm
from social.models import Author, FollowRequest, Entry, EntryLike, EntryVisibility


@login_required
def home_page(request):
    current_author = getattr(request.user, "author_profile", None)
    feed_entries = []

    if current_author:
        # ACCEPTED follows for friends-only and stream logic... We need to refactor ts
        following_ids = list(FollowRequest.objects.filter(
            actor=current_author,
            status=FollowRequest.Status.ACCEPTED
        ).values_list('object_id', flat=True))
        mutual_friend_ids = list(FollowRequest.objects.filter(
            actor__id__in=following_ids,
            object=current_author,
            status=FollowRequest.Status.ACCEPTED
        ).values_list('actor_id', flat=True))
        # Include PENDING follows for UNLISTED: a post is only in our DB if the
        # remote already accepted us as a follower and delivered it, even if our
        # local follow record hasn't synced to ACCEPTED yet
        unlisted_author_ids = list(FollowRequest.objects.filter(
            actor=current_author,
            status__in=[FollowRequest.Status.ACCEPTED, FollowRequest.Status.PENDING]
        ).values_list('object_id', flat=True))

        feed_entries = Entry.objects.filter(
            Q(visibility=EntryVisibility.PUBLIC) |
            Q(visibility=EntryVisibility.UNLISTED, author__id__in=unlisted_author_ids) |
            Q(visibility=EntryVisibility.FRIENDS_ONLY, author__id__in=mutual_friend_ids) |
            Q(author=current_author)
        ).exclude(visibility=EntryVisibility.DELETED).annotate(like_count=Count('likes')).order_by('-published_at')

        incoming_follow_requests_count = 0
        if current_author:
            incoming_follow_requests_count = FollowRequest.objects.filter(
                object=current_author,
                status=FollowRequest.Status.PENDING
            ).count() 

    liked_entry_ids = []
    if current_author:
        liked_entry_ids = list(
            EntryLike.objects.filter(author=current_author)
            .values_list('entry_id', flat=True)
        )

    return render(request, 'home.html', {
        "feed_entries": feed_entries,
        "incoming_follow_requests_count": incoming_follow_requests_count,
        "liked_entry_ids": liked_entry_ids,
    })


@never_cache
def register_page(request):
    '''
    register flow
    1. receives post data
    2. creates form
    3. validates form data
    4. creates user
    5. creates author
    6. return to login page
    '''
    if request.method == 'POST':
        form = RegisterForm(request.POST) #cleans data

        if form.is_valid(): #validating form fields
            user = form.save(commit=False) #takes validated data in form.cleaned_data, creates a new user object, commits to db, returns that user instance (commit=false doesnt save it to db yet just puts it in memory) -> to hash password before saving
            user.set_password(form.cleaned_data["password"]) #hashes password
            user.is_active = False #user needs admin approval to activate
            user.save()


            messages.success(
                request,
                "Your account has been created and is pending approval from the node admin."
            )
            return redirect("login_page")
    else:
        form = RegisterForm()
        
    return render(request, 'register.html', {'form': form})

@never_cache
@ensure_csrf_cookie
def login_page(request):
    # If user is already logged in, redirect to home
    if request.user.is_authenticated:
        return redirect('home')
    
    if request.method == 'POST':
        username = request.POST.get("username")
        password = request.POST.get("password")

        #checking if the user is registered but not approved
        existing = User.objects.filter(username=username).first()
        if existing and not existing.is_active:
            return render(request, "login.html", {
                "error": "Account pending node admin approval."
            })
        
        user = authenticate(request, username=username, password=password) #returns None of user and password dont match in db and returns user if it does

        if user is not None:
            login(request, user)
            # Check for 'next' parameter, otherwise go to home
            next_url = request.GET.get('next', 'home')
            return redirect(next_url)
        else:
            return render(request, 'login.html',
                          {
                              'error': 'Invalid username or password!'
                          })
    
    return render(request, 'login.html')

def logout_page(request):
    if request.method == 'POST':
        logout(request)
        return redirect('login_page')
    return redirect('home')