import requests
from urllib.parse import urlparse
import logging
from social.models import Node

logger = logging.getLogger(__name__)

def get_node_for_url(url: str):
    """
    Given a remote URL, parses its host and looks up the corresponding Node in the database.
    Matches either the host directly, or if the URL starts with the node's api_base/host.
    """
    parsed_url = urlparse(url)
    # Reconstruct the base host e.g., "https://example.com"
    base_host = f"{parsed_url.scheme}://{parsed_url.netloc}"
    
    # We prioritize matching api_base first, then host, just in case
    # Often node.host and node.api_base are similar but we should check both.
    
    for node in Node.objects.filter(is_active=True, is_approved=True):
        if url.startswith(node.api_base) or url.startswith(node.host) or node.host.startswith(base_host):
            return node
            
    return None

def make_authenticated_request(method: str, url: str, **kwargs):
    """
    A wrapper around requests.request() that automatically looks up the Node
    associated with the URL and attaches the correct HTTP Basic Auth credentials
    if the Node exists in the database.
    
    :param method: The HTTP method (e.g., 'GET', 'POST')
    :param url: The URL to make the request to
    :param kwargs: Additional arguments to pass to requests.request (e.g., json, data, headers)
    :return: requests.Response object
    """
    node = get_node_for_url(url)
    
    if node and node.outbound_username and node.outbound_password:
        # Attach the outbound credentials using HTTP Basic Auth
        kwargs['auth'] = (node.outbound_username, node.outbound_password)
        logger.debug(f"Making authenticated {method} request to {url} using Node credentials for {node.host}")
    else:
        logger.debug(f"Making unauthenticated {method} request to {url}")
        
    # Default timeout to prevent hanging if not provided
    if 'timeout' not in kwargs:
        kwargs['timeout'] = 10
        
    return requests.request(method, url, **kwargs)
