import uuid
import requests
import logging
from .models import Author, FollowRequest, Node
from .serializers import EntrySerializer
from .utils.network import make_authenticated_request

logger = logging.getLogger(__name__)


def find_node_for_author(author):
    """
    Find an active, approved Node for a remote author.
    Uses api_base prefix matching against the author's fqid to avoid
    fragile exact-match comparisons on the host field (which can differ
    in trailing slash, scheme, or path depending on how the admin entered it).
    """
    fqid = (author.fqid or "").rstrip("/")
    for node in Node.objects.filter(is_active=True, is_approved=True):
        if fqid.startswith(node.api_base.rstrip("/")):
            return node
    return None


def _author_dict(author):
    """Build a full author dict for outbound payloads (wheat/midnight format)."""
    fqid = author.fqid or ""
    serial = fqid.rstrip("/").split("/")[-1]
    if "/api/authors/" in fqid:
        host = fqid[:fqid.index("/api/authors/")] + "/api/"
    else:
        host = author.host

    # remove /api from profile page path
    web = fqid.replace("/api/authors/", "/authors/", 1)
    if not web.endswith("/"):
        web += "/"
    return {
        "type": "author",
        "id": fqid,
        "serial": serial,
        "host": host,
        "displayName": author.display_name,
        "github": author.github or "",
        "profileImage": author.profile_image or "",
        "web": web,
    }


def send_like_to_remote_author(local_author, entry):
    """
    Send a Like activity to the inbox of a remote entry's author.
    Called when a local user likes a post that belongs to a remote author.
    """
    remote_author = entry.author
    if remote_author.is_local:
        return

    node = find_node_for_author(remote_author)
    if not node:
        logger.warning(f"No active approved node for host {remote_author.host}")
        return

    remote_author_id = remote_author.fqid.rstrip("/").split("/")[-1]
    inbox_url = f"{node.api_base.rstrip('/')}/authors/{remote_author_id}/inbox"

    payload = {
        "type": "like",
        "id": f"{local_author.fqid.rstrip('/')}/liked/{uuid.uuid4().hex}",
        "actor": local_author.fqid,
        "author": _author_dict(local_author),
        "object": entry.fqid,
    }

    try:
        response = make_authenticated_request("POST", inbox_url, json=payload)
        if response.status_code not in [200, 201, 202, 204]:
            logger.warning(f"Failed to send Like to {inbox_url}: {response.status_code}")
    except Exception as e:
        logger.error(f"Error sending Like to {inbox_url}: {e}")


def send_unlike_to_remote_author(local_author, entry):
    """
    Send an Unlike activity to the inbox of a remote entry's author.
    Called when a local user unlikes a post that belongs to a remote author.
    """
    remote_author = entry.author
    if remote_author.is_local:
        return

    node = find_node_for_author(remote_author)
    if not node:
        logger.warning(f"No active approved node for host {remote_author.host}")
        return

    remote_author_id = remote_author.fqid.rstrip("/").split("/")[-1]
    inbox_url = f"{node.api_base.rstrip('/')}/authors/{remote_author_id}/inbox"

    payload = {
        "type": "unlike",
        "summary": f"{local_author.display_name} removed their like",
        "actor": local_author.fqid,
        "author": _author_dict(local_author),
        "object": entry.fqid,
    }

    try:
        response = make_authenticated_request("POST", inbox_url, json=payload)
        if response.status_code not in [200, 201, 202, 204]:
            logger.warning(f"Failed to send Unlike to {inbox_url}: {response.status_code}")
    except Exception as e:
        logger.error(f"Error sending Unlike to {inbox_url}: {e}")


def send_comment_to_remote_author(local_author, comment, entry):
    """
    Send a Comment activity to the inbox of a remote entry's author.
    Called when a local user comments on a post that belongs to a remote author.
    """
    remote_author = entry.author
    if remote_author.is_local:
        return

    node = find_node_for_author(remote_author)
    if not node:
        logger.warning(f"No active approved node for host {remote_author.host}")
        return

    remote_author_id = remote_author.fqid.rstrip("/").split("/")[-1]
    inbox_url = f"{node.api_base.rstrip('/')}/authors/{remote_author_id}/inbox"

    payload = {
        "type": "comment",
        "id": comment.fqid,
        "actor": local_author.fqid,
        "author": _author_dict(local_author),
        "comment": comment.content,   # midnight format
        "content": comment.content,   # wheat format
        "contentType": comment.content_type,
        "object": entry.fqid,         # kept for backward compat
        "entry": entry.fqid,          # wheat + midnight format
    }

    try:
        response = make_authenticated_request("POST", inbox_url, json=payload)
        if response.status_code not in [200, 201, 202, 204]:
            logger.warning(f"Failed to send Comment to {inbox_url}: {response.status_code}")
    except Exception as e:
        logger.error(f"Error sending Comment to {inbox_url}: {e}")


def deliver_comment_to_remote_followers(comment, entry):
    """
    When a comment is created on a LOCAL post, deliver it to all remote followers
    of the post author so they can see the comment.
    """
    author = entry.author
    followers = FollowRequest.objects.filter(
        object=author,
        status=FollowRequest.Status.ACCEPTED,
    ).select_related('actor')

    payload = {
        "type": "comment",
        "id": comment.fqid,
        "actor": comment.author.fqid,
        "author": _author_dict(comment.author),
        "comment": comment.content,   # midnight format
        "content": comment.content,   # wheat format
        "contentType": comment.content_type,
        "object": entry.fqid,         # kept for backward compat
        "entry": entry.fqid,          # wheat + midnight format
    }

    for follow_request in followers:
        follower = follow_request.actor
        if follower.is_local:
            continue
        node = find_node_for_author(follower)
        if not node:
            logger.warning(f"No active approved node found for host {follower.host}")
            continue
        follower_id = follower.fqid.rstrip("/").split("/")[-1]
        inbox_url = f"{node.api_base.rstrip('/')}/authors/{follower_id}/inbox"
        try:
            response = make_authenticated_request("POST", inbox_url, json=payload)
            if response.status_code not in [200, 201, 202, 204]:
                logger.warning(f"Failed to deliver comment to {inbox_url}: {response.status_code}")
        except Exception as e:
            logger.error(f"Error delivering comment to {inbox_url}: {e}")

#Git add
def deliver_like_to_remote_followers(like, entry):
    """
    When a local post is liked, deliver the Like to all remote followers
    of the post author so they can see the updated like count.
    """
    author = entry.author
    followers = FollowRequest.objects.filter(
        object=author,
        status=FollowRequest.Status.ACCEPTED,
    ).select_related('actor')

    payload = {
        "type": "like",
        "id": like.fqid,
        "actor": like.author.fqid,
        "author": _author_dict(like.author),
        "object": entry.fqid,
    }

    for follow_request in followers:
        follower = follow_request.actor
        if follower.is_local:
            continue
        node = find_node_for_author(follower)
        if not node:
            logger.warning(f"No active approved node found for host {follower.host}")
            continue
        follower_id = follower.fqid.rstrip("/").split("/")[-1]
        inbox_url = f"{node.api_base.rstrip('/')}/authors/{follower_id}/inbox"
        try:
            response = make_authenticated_request("POST", inbox_url, json=payload)
            if response.status_code not in [200, 201, 202, 204]:
                logger.warning(f"Failed to deliver like to {inbox_url}: {response.status_code}")
        except Exception as e:
            logger.error(f"Error delivering like to {inbox_url}: {e}")

#
def _fan_out_to_remote_followers(post_author, payload):
    """Generic helper: POST an activity payload to all remote followers' inboxes."""
    followers = FollowRequest.objects.filter(
        object=post_author, status=FollowRequest.Status.ACCEPTED,
    ).select_related('actor')
    for fr in followers:
        follower = fr.actor
        if follower.is_local:
            continue
        node = find_node_for_author(follower)
        if not node:
            continue
        follower_id = follower.fqid.rstrip("/").split("/")[-1]
        inbox_url = f"{node.api_base.rstrip('/')}/authors/{follower_id}/inbox"
        try:
            response = make_authenticated_request("POST", inbox_url, json=payload)
            if response.status_code not in [200, 201, 202, 204]:
                logger.warning(f"Failed to fan-out to {inbox_url}: {response.status_code}")
        except Exception as e:
            logger.error(f"Error fanning-out to {inbox_url}: {e}")

def deliver_comment_delete_to_remote_followers(comment, entry):
    """When a comment on a local post is deleted, notify all remote followers."""
    _fan_out_to_remote_followers(entry.author, {
        "type": "Delete",
        "actor": comment.author.fqid,
        "object": {
            "id": comment.fqid,
            "type": "Comment",
        },
    })

def send_comment_delete_to_remote_author(local_author, comment, entry):
    """When a comment on a remote post is deleted, notify the post author's inbox."""
    remote_author = entry.author
    if remote_author.is_local:
        return
    node = find_node_for_author(remote_author)
    if not node:
        return
    remote_id = remote_author.fqid.rstrip("/").split("/")[-1]
    inbox_url = f"{node.api_base.rstrip('/')}/authors/{remote_id}/inbox"
    try:
        make_authenticated_request("POST", inbox_url, json={
            "type": "Delete",
            "actor": local_author.fqid,
            "object": {
                "id": comment.fqid,
                "type": "Comment",
            },
        })
    except Exception as e:
        logger.error(f"Error sending comment delete to {inbox_url}: {e}")


def send_comment_like_to_remote_author(local_author, comment_like, comment):
    """Send a Like(comment) to the inbox of the remote post author."""
    remote_author = comment.entry.author
    if remote_author.is_local:
        return
    node = find_node_for_author(remote_author)
    if not node:
        return
    remote_id = remote_author.fqid.rstrip("/").split("/")[-1]
    inbox_url = f"{node.api_base.rstrip('/')}/authors/{remote_id}/inbox"
    try:
        response = make_authenticated_request("POST", inbox_url, json={
            "type": "like",
            "id": comment_like.fqid,
            "actor": local_author.fqid,
            "author": _author_dict(local_author),
            "object": comment.fqid,
        })
        if response.status_code not in [200, 201, 202, 204]:
            logger.warning(f"Failed to send comment like to {inbox_url}: {response.status_code}")
    except Exception as e:
        logger.error(f"Error sending comment like to {inbox_url}: {e}")

def send_comment_unlike_to_remote_author(local_author, comment):
    """Notify the remote post author that a local user unliked a comment on their post."""
    remote_author = comment.entry.author  # notify the post author, not the comment author
    if remote_author.is_local:
        return

    node = find_node_for_author(remote_author)
    if not node:
        logger.warning(f"No active node for {remote_author.fqid}")
        return

    remote_id = remote_author.fqid.rstrip("/").split("/")[-1]
    inbox_url = f"{node.api_base.rstrip('/')}/authors/{remote_id}/inbox"

    payload = {
        "type": "unlike",
        "actor": local_author.fqid,
        "author": _author_dict(local_author),
        "object": comment.fqid,
    }

    try:
        response = make_authenticated_request("POST", inbox_url, json=payload)
        if response.status_code not in [200, 201, 202, 204]:
            logger.warning(f"Failed to send comment unlike to {inbox_url}: {response.status_code}")
    except Exception as e:
        logger.error(f"Error sending comment unlike to {inbox_url}: {e}")

def deliver_comment_like_to_remote_followers(comment_like, comment):
    """Fan out a comment Like to all remote followers of the local post author."""
    _fan_out_to_remote_followers(comment.entry.author, {
        "type": "like",
        "id": comment_like.fqid,
        "actor": comment_like.author.fqid,
        "author": _author_dict(comment_like.author),
        "object": comment.fqid,
    })

def deliver_unlike_to_remote_followers(post_author, object_fqid, actor_fqid):
    """Fan out an 'unlike' to remote followers of the post author"""
    payload = {
        "type": "unlike",
        "actor": actor_fqid,
        "object": object_fqid,
    }
    _fan_out_to_remote_followers(post_author, payload)


def deliver_entry_to_remote_followers(entry):
    """
    When a post is created/edited, send it to all remote followers' inboxes
    """
    author = entry.author

    #Get all accepted followers of this author
    followers = FollowRequest.objects.filter(
        object=author,
        status=FollowRequest.Status.ACCEPTED,
    ).select_related('actor')

    entry_data = EntrySerializer(entry).data
    entry_data["type"] = "entry"

    for follow_request in followers:
        follower = follow_request.actor

        #Skip local followers
        if follower.is_local:
            continue

        #Find the node for this follower
        node = find_node_for_author(follower)

        if not node:
            logger.warning(f"No active approved node found for host {follower.host}")
            continue

        inbox_url = f"{node.api_base.rstrip('/')}/authors/{follower.fqid.rstrip('/').split('/')[-1]}/inbox"

        try:
            response = make_authenticated_request(
                "POST",
                inbox_url,
                json=entry_data
            )
            if response.status_code not in [200, 201, 202, 204]:
                logger.warning(f"Failed to deliver to {inbox_url}: {response.status_code}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Error delivering to {inbox_url}: {e}")


def get_or_create_remote_author(author_data):
    """
    Create a local Author row for a remote author if it does not already exist.
    """
    fqid = author_data.get("id")
    if not fqid:
        return None

    # Normalize trailing slashes to prevent duplicated Remote Authors
    fqid = fqid.rstrip("/")

    existing = Author.objects.filter(fqid=fqid).first()
    if existing:
        # If the stored display name looks like a UUID (i.e. no real name was saved),
        # try to fetch the real name from the remote node now.
        try:
            uuid.UUID(existing.display_name)
            is_uuid_name = True
        except (ValueError, AttributeError):
            is_uuid_name = False

        profile_img = author_data.get("profileImage") or author_data.get("profile_image")
        
        profile_img_raw = author_data.get("profileImage") or author_data.get("profile_image")
        profile_img = profile_img_raw if profile_img_raw and len(profile_img_raw) <= 512 else ""
        provided_name = author_data.get("displayName") or author_data.get("display_name")
        
        # If the existing user doesn't have a profile image or has a UUID name, we must fetch
        needs_fetch = False
        if is_uuid_name and not provided_name:
            needs_fetch = True
        if not getattr(existing, 'profile_image', None) and not profile_img:
            needs_fetch = True
            
        if needs_fetch:
            try:
                response = make_authenticated_request("GET", fqid, timeout=5)
                if response.status_code == 200:
                    remote_profile = response.json()
                    provided_name = provided_name or remote_profile.get("displayName") or remote_profile.get("display_name")
                    raw_img = remote_profile.get("profileImage") or remote_profile.get("profile_image")
                    profile_img = profile_img or (raw_img if raw_img and len(raw_img) <= 512 else "")
            except Exception as e:
                logger.warning(f"Could not fetch remote author profile from {fqid}: {e}")
                
        updates = {}
        if is_uuid_name and provided_name:
            updates["display_name"] = provided_name
            
        if profile_img is not None and getattr(existing, 'profile_image', None) != profile_img:
            updates["profile_image"] = profile_img or ""
            
        if updates:
            for k, v in updates.items():
                setattr(existing, k, v)
            existing.save(update_fields=list(updates.keys()))

        return existing

    parts = fqid.split("/")
    if len(parts) >= 3:
        host = f"{parts[0]}//{parts[2]}/"
    else:
        host = ""

    display_name = author_data.get("displayName") or author_data.get("display_name")

    # If no display name was provided, fetch the author's profile from their remote node
    profile_img = author_data.get("profileImage") or author_data.get("profile_image")

    if not display_name or not profile_img:
        try:
            response = make_authenticated_request("GET", fqid, timeout=5)
            if response.status_code == 200:
                remote_profile = response.json()
                display_name = display_name or remote_profile.get("displayName") or remote_profile.get("display_name")
                profile_img = profile_img or remote_profile.get("profileImage") or remote_profile.get("profile_image")
        except Exception as e:
            logger.warning(f"Could not fetch remote author profile from {fqid}: {e}")

    # Final fallback: last segment of the URL (often a UUID, but better than nothing)
    if not display_name:
        display_name = fqid.rstrip("/").split("/")[-1]

    remote_author = Author.objects.create(
        fqid=fqid,
        host=host,
        display_name=display_name,
        profile_image=profile_img or "",
        is_local=False,
    )
    return remote_author


def sync_pending_outbound_follows(local_author):
    """
    For each PENDING outbound follow to a remote author, poll the remote's
    followers endpoint to see if the follow was accepted. Updates local DB if so.
    Handles nodes that don't send back Accept activities.
    """
    pending_follows = FollowRequest.objects.filter(
        actor=local_author,
        status=FollowRequest.Status.PENDING,
    ).select_related('object')

    for follow_req in pending_follows:
        remote_author = follow_req.object
        if remote_author.is_local:
            continue

        node = find_node_for_author(remote_author)
        if not node:
            continue

        remote_author_id = remote_author.fqid.rstrip("/").split("/")[-1]
        check_url = f"{node.api_base.rstrip('/')}/authors/{remote_author_id}/followers/{local_author.fqid}/"

        try:
            resp = make_authenticated_request("GET", check_url, timeout=5)
            if resp.status_code == 200:
                follow_req.status = FollowRequest.Status.ACCEPTED
                follow_req.save()
                logger.info(f"Synced: {local_author} confirmed as follower of {remote_author}")
        except Exception as e:
            logger.debug(f"Could not check follow status for {remote_author.fqid}: {e}")


def send_accept_to_remote_author(local_author, remote_follower):
    """
    Send an Accept activity to a remote follower's inbox after we accept their follow request.
    Called when a local author accepts a follow request from a remote author.
    """
    known_node = find_node_for_author(remote_follower)

    if not known_node:
        logger.warning(f"No active approved node found for host {remote_follower.host}")
        return False

    follower_id = remote_follower.fqid.rstrip("/").split("/")[-1]
    inbox_url = f"{known_node.api_base.rstrip('/')}/authors/{follower_id}/inbox"

    payload = {
        "type": "accept",
        "actor": local_author.fqid,
        "object": {
            "type": "follow",
            "actor": remote_follower.fqid,
            "object": local_author.fqid,
        },
    }

    try:
        response = make_authenticated_request("POST", inbox_url, json=payload)
        if response.status_code in [200, 201, 202, 204]:
            return True
        logger.warning(f"Failed to send Accept to {inbox_url}: {response.status_code}")
        return False
    except Exception as e:
        logger.error(f"Error sending Accept to {inbox_url}: {e}")
        return False


def send_follow_to_remote_author(local_author, remote_author):
    """
    Send a Follow activity from a local author to a remote author's inbox.
    """
    known_node = find_node_for_author(remote_author)

    if not known_node:
        logger.warning(f"No active approved node found for host {remote_author.host}")
        return False

    remote_author_id = remote_author.fqid.rstrip("/").split("/")[-1]
    inbox_url = f"{known_node.api_base.rstrip('/')}/authors/{remote_author_id}/inbox"

    payload = {
        "type": "follow",
        "summary": f"{local_author.display_name} wants to follow {remote_author.display_name}",
        "id": f"{local_author.fqid.rstrip('/')}/follow/{uuid.uuid4()}",
        "actor": _author_dict(local_author),
        "object": _author_dict(remote_author),
    }

    try:
        response = make_authenticated_request(
            "POST",
            inbox_url,
            json=payload,
        )
        if response.status_code not in [200, 201, 202, 204]:
            logger.warning(f"Failed to send Follow to {inbox_url}: {response.status_code}")
        return response.status_code in [200, 201, 202, 204]
    
    except requests.exceptions.RequestException as e:
        logger.error(f"Error sending follow to {inbox_url}: {e}")
        return False


def send_reject_to_remote_author(local_author, remote_follower):
    """
    Notify a remote follower that their follow request was rejected.
    This lets their node reset the follow status so they can re-request.
    """
    node = find_node_for_author(remote_follower)
    if not node:
        logger.warning(f"No active approved node found for host {remote_follower.host}")
        return False

    follower_id = remote_follower.fqid.rstrip("/").split("/")[-1]
    inbox_url = f"{node.api_base.rstrip('/')}/authors/{follower_id}/inbox"

    payload = {
        "type": "reject",
        "actor": local_author.fqid,
        "object": {
            "type": "follow",
            "actor": remote_follower.fqid,
            "object": local_author.fqid,
        },
    }
    try:
        response = make_authenticated_request("POST", inbox_url, json=payload)
        if response.status_code in [200, 201, 202, 204]:
            return True
        logger.warning(f"Failed to send Reject to {inbox_url}: {response.status_code}")
        return False
    except Exception as e:
        logger.error(f"Error sending Reject to {inbox_url}: {e}")
        return False


def send_unfollow_to_remote_author(actor, target):
    """
    Send an Unfollow/Undo Follow activity to the remote author's inbox
    """
    node = find_node_for_author(target)

    if not node:
        logger.warning(f"No active approved node found for host {target.host}")
        return

    inbox_url = f"{node.api_base.rstrip('/')}/authors/{target.fqid.rstrip('/').split('/')[-1]}/inbox"

    unfollow_data = {
        "type": "unfollow",
        "actor": actor.fqid,
        "object": target.fqid,
    }

    try:
        response = make_authenticated_request("POST", inbox_url, json=unfollow_data)
        if response.status_code not in [200, 201, 202, 204]:
            logger.warning(f"Failed to deliver Unfollow to {inbox_url}: {response.status_code}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Error delivering Unfollow to {inbox_url}: {e}")

def sync_all_remote_profiles():
    """
    Iterates over all remote authors and forcefully fetches their latest
    profile information (like displayName and profileImage).
    Call this periodically or via a management command to adapt to changes
    from other nodes when they aren't actively posting.
    """
    from social.models import Author
    from social.utils.network import make_authenticated_request

    remote_authors = Author.objects.filter(is_local=False)
    updated_count = 0
    for author in remote_authors:
        try:
            response = make_authenticated_request("GET", author.fqid, timeout=10)
            if response.status_code == 200:
                data = response.json()
                profile_img = data.get("profileImage") or data.get("profile_image")
                display_name = data.get("displayName") or data.get("display_name")
                
                updates = {}
                if profile_img and getattr(author, 'profile_image', None) != profile_img:
                    updates['profile_image'] = profile_img
                if display_name and getattr(author, 'display_name', None) != display_name:
                    updates['display_name'] = display_name
                    
                if updates:
                    for k, v in updates.items():
                        setattr(author, k, v)
                    author.save(update_fields=list(updates.keys()))
                    updated_count += 1
        except Exception as e:
            logger.warning(f"Failed to sync remote profile for {author.fqid}: {e}")
            
    return updated_count
