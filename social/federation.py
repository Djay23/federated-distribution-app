import requests
import logging
from .models import Author, FollowRequest, Node
from .serializers import EntrySerializer
from .utils.network import make_authenticated_request

logger = logging.getLogger(__name__)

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
    entry_data["type"] = "Post"

    for follow_request in followers:
        follower = follow_request.actor

        #Skip local followers
        if follower.is_local:
            continue

        #Find the node for this follower
        node = Node.objects.filter(host=follower.host, is_active=True, is_approved=True,).first()

        if not node:
            logger.warning(f"No active approved node found for host {follower.host}")
            continue

        inbox_url = f"{node.api_base.rstrip('/')}/authors/{follower.fqid.rstrip('/').split('/')[-1]}/inbox/"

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

    existing = Author.objects.filter(fqid=fqid).first()
    if existing:
        return existing

    parts = fqid.split("/")
    if len(parts) >= 3:
        host = f"{parts[0]}//{parts[2]}/"
    else:
        host = ""

    display_name = (
        author_data.get("displayName")
        or author_data.get("display_name")
        or fqid.rstrip("/").split("/")[-1]
    )

    remote_author = Author.objects.create(
        fqid=fqid,
        host=host,
        display_name=display_name,
        is_local=False,
    )
    return remote_author


def send_accept_to_remote_author(local_author, remote_follower):
    """
    Send an Accept activity to a remote follower's inbox after we accept their follow request.
    Called when a local author accepts a follow request from a remote author.
    """
    known_node = Node.objects.filter(
        is_active=True,
        is_approved=True,
        host=remote_follower.host,
    ).first()

    if not known_node:
        logger.warning(f"No active approved node found for host {remote_follower.host}")
        return False

    follower_url = remote_follower.fqid.rstrip("/")
    inbox_url = f"{follower_url}/inbox/"

    payload = {
        "type": "Accept",
        "actor": local_author.fqid,
        "object": {
            "type": "Follow",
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
    known_node = Node.objects.filter(
        is_active=True,
        is_approved=True,
    ).filter(
        host=remote_author.host
    ).first()

    if not known_node:
        logger.warning(f"No active approved node found for host {remote_author.host}")
        return False

    author_url = remote_author.fqid.rstrip("/")
    inbox_url = f"{author_url}/inbox/"


    payload = {
        "type": "Follow",
        "id": f"{local_author.fqid.rstrip('/')}/follow/{author_url.split('/')[-1]}",
        "actor": local_author.fqid,
        "object": remote_author.fqid,
    }

    try:
        response = make_authenticated_request(
            "POST",
            inbox_url,
            json=payload,
        )
        return response.status_code in [200, 201, 202, 204]
    except requests.exceptions.RequestException as e:
        logger.error(f"Error sending follow to {inbox_url}: {e}")
        return False
    