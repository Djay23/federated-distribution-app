import requests
from django.utils import timezone
from datetime import timedelta
from .models import Entry, EntryVisibility, EntryContentType
from datetime import datetime

GITHUB_EVENTS_URL = "https://api.github.com/users/{username}/events/public"

def username_from_github_url(url: str) -> str | None:
    """
    helper function to get the authors github username from the url entered in their profile
    """
    if not url:
        return None
    url = url.strip().rstrip("/")
    if "github.com/" not in url:
        return None
    return url.split("github.com/")[-1].split("/")[0] or None

def event_to_entry_fields(event: dict) -> tuple[str, str]:
    """
    Formats a github event for the enty
    """
    etype = event.get("type", "Event")
    repo = (event.get("repo") or {}).get("name", "")
    created_at = event.get("created_at", "")
    payload = event.get("payload", {})

    title = f"GitHub Activity"
    content = f""

    if etype == "PushEvent":
        commits = payload.get("commits", [])
        count = len(commits)
        if count == 0:
            title = "Updated a repository"
            content = f"Updated a repository named {repo}."
        else:
            title = f"Pushed {count} commit{'s' if count != 1 else ''}"
            content = f"Pushed {count} commit{'s' if count != 1 else ''} to a repo named {repo}.\n\n"
            for c in commits[:3]:
                content += f"- {c.get('message', '').strip()}\n" #message is the commit message

    elif etype == "PullRequestEvent":
        action = payload.get("action", "updated")
        pr = payload.get("pull_request") or {}
        title = f"{action.capitalize()} a pull request"
        content = f"{action.capitalize()} PR \"{pr.get('title', '')}\" in a repo named {repo}."

    elif etype == "IssuesEvent":
        action = payload.get("action", "updated")
        issue = payload.get("issue") or {}
        title = f"{action.capitalize()} an issue"
        content = f"{action.capitalize()} issue \"{issue.get('title', '')}\" in a repo named {repo}."

    elif etype == "IssueCommentEvent":
        issue = payload.get("issue") or {}
        comment = payload.get("comment") or {}
        title = "Commented on an issue"
        content = (
            f"Commented on the issue titled \"{issue.get('title', '')}\" in a repo named {repo}.\n\n"
            f"Comment preview:\n"
            f"{(comment.get('body') or '')[:200]}"
        )

    elif etype == "CreateEvent":
        ref_type = payload.get("ref_type", "repository")
        ref = payload.get("ref", "")
        if ref:
            title = f"Created {ref_type} {ref}" #ref_type is what was created, ref is the name of what was created
            content = f"Created {ref_type} \"{ref}\" in {repo}."
        else:
            title = f"Created a {ref_type}"
            content = f"Created a new {ref_type} in a repo named {repo}."

    else:
        title = f"GitHub: {etype}"
        content = f"{etype} occurred in a repository named {repo}."

    if created_at:
        formatted_time = format_github_time_local(created_at)
        content += f"\n{formatted_time}"

    return title, content

def import_github_activity_for_author(author, limit: int = 5, throttle_minutes: int = 10) -> int:
    """
    Fetch author's public GitHub activity and create PUBLIC Entries for new events.
    Returns number of new entries created.
    """
    if not author.github:
        return 0

    
    now = timezone.now()
    if author.last_github_sync and now - author.last_github_sync < timedelta(minutes=throttle_minutes):
        return 0
    
    username = username_from_github_url(author.github)
    if not username:
        return 0
    
    resp = requests.get(GITHUB_EVENTS_URL.format(username=username), timeout=5)
    if resp.status_code != 200:
        return 0

    events = resp.json()[:limit] #converts json response to python dict and limits to 5 events
    created = 0

    base = getattr(author, "host", "") or "" #sets base to the url of the author nodes host
    base = base.rstrip("/") + "/" if base else ""

    for event in events:
        event_id = event.get("id")
        if not event_id:
            continue

        if Entry.objects.filter(github_event_id=event_id).exists():
            continue

        title, content = event_to_entry_fields(event)

        #creating an entry on the node for the github event
        serial = event_id  #event_id is sufficient for the serial as it is unique amoung the other events
        fqid = f"{base}authors/{author.id}/posts/{serial}" 
        
        Entry.objects.create(
            author=author,
            fqid=fqid,
            serial=serial,
            title=title,
            content=content,
            content_type=EntryContentType.PLAIN,
            visibility=EntryVisibility.PUBLIC,
            published_at=timezone.now(),
            github_event_id=event_id,
        )
        created += 1

    author.last_github_sync = now
    author.save(update_fields=["last_github_sync"])

    return created

def format_github_time_local(iso_str: str) -> str:
    try:
        #parsing github ISO format
        dt = datetime.strptime(iso_str, "%Y-%m-%dT%H:%M:%SZ")

        #setting the timzone to UTC as github times are in UTC
        dt = dt.replace(tzinfo=timezone.utc)

        #now convert to local timezone
        local_dt = timezone.localtime(dt)

        return local_dt.strftime("At %-I:%M %p on %B %-d, %Y")
    except Exception:
        return f"At {iso_str}"