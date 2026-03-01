from django.contrib.auth.models import User
from .forms import RegisterForm
from social.models import Author
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.contrib import messages
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie

@login_required
def home_page(request):
    from social.models import FollowRequest, Entry, EntryVisibility
    
    current_author = getattr(request.user, "author_profile", None)
    feed_entries = []
    
    if current_author:
        # Find all authors this user is following
        following_requests = FollowRequest.objects.filter(
            actor=current_author, 
            status=FollowRequest.Status.ACCEPTED
        )
        followed_authors = [req.object for req in following_requests]
        
        # Get their PUBLIC and FRIENDS_ONLY posts
        feed_entries = Entry.objects.filter(
            author__in=followed_authors,
            visibility__in=[EntryVisibility.PUBLIC, EntryVisibility.FRIENDS_ONLY]
        ).exclude(visibility=EntryVisibility.DELETED).order_by('-published_at')

    return render(request, 'home.html', {"feed_entries": feed_entries})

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
            user = form.save(commit=False) #takes validated data in form.cleaned_data, creates a new user object, commits to db, returns that user instance (commit=false doesnt save it to db yet just puts it in memory)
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
        
        user = authenticate(request, username=username, password=password)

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