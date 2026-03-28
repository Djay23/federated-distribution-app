import base64
import binascii

from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from social.models import Node

class NodeUser:
    """
    A lightweight proxy object intended to act as `request.user` for incoming Node requests.
    Satisfies DRF's `IsAuthenticated` permission class while preventing Nodes from 
    accidentally acting as real local users.
    """
    is_authenticated = True
    is_anonymous = False
    id = None # Nodes don't have a django local User ID
    
    def __init__(self, node):
        self.node = node

    def __str__(self):
        return f"NodeUser({self.node.host})"


class NodeAuthentication(BaseAuthentication):
    """
    Custom HTTP Basic Authentication for remote Nodes connecting to us.
    Examines the `Authorization: Basic ...` header. If the credentials match an 
    active, approved Node's `inbound_username` and `inbound_password`, we authenticate the request!
    
    If no Node matches, it returns None, enabling DRF to seamlessly fallback 
    to standard BasicAuthentication (incase it's a real local user).
    """
    
    def authenticate(self, request):
        auth_header = request.META.get('HTTP_AUTHORIZATION', b'')
        if isinstance(auth_header, str):
            auth_header = auth_header.encode('iso-8859-1')

        if not auth_header.startswith(b'Basic '):
            return None # Not basic auth, skip

        try:
            auth_decoded = base64.b64decode(auth_header[6:]).decode('utf-8')
            username, password = auth_decoded.split(':', 1)
        except (ValueError, UnicodeDecodeError, binascii.Error):
            raise AuthenticationFailed('Invalid basic header. Credentials not correctly base64 encoded')

        # Check if any Node matches these inbound credentials
        node = Node.objects.filter(
            inbound_username=username,
            inbound_password=password,
            is_active=True,
            is_approved=True
        ).first()

        if not node:
            # We explicitly raise AuthenticationFailed instead of returning None
            # because if basic auth credentials are provided but fail validation,
            # this request should be rejected as Unauthorized (401) immediately
            # rather than falling back to default Django User authentication.
            raise AuthenticationFailed('Invalid node username/password.')

        # Success! Return the proxy NodeUser and the Node object as the auth token
        return (NodeUser(node), node)

    def authenticate_header(self, request):
        return 'Basic realm="Node API"'
