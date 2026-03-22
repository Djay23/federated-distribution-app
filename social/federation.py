import requests
import logging
from .models import FollowRequest, Node
from .serializers import EntrySerializer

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
        node = Node.objects.filter(
            host=follower.host,
            is_active=True,
            is_approved=True,
        ).first()

        if not node:
            logger.warning(f"No active approved node found for host {follower.host}")
            continue

        inbox_url = f"{node.api_base.rstrip('/')}/authors/{follower.fqid.rstrip('/').split('/')[-1]}/inbox/"

        try:
            response = requests.post(
                inbox_url,
                json=entry_data,
                auth=(node.outbound_username, node.outbound_password),
                timeout=10,
            )
            if response.status_code not in [200, 201]:
                logger.warning(f"Failed to deliver to {inbox_url}: {response.status_code}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Error delivering to {inbox_url}: {e}")