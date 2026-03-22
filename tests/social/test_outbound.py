from django.test import TestCase
from unittest.mock import patch, MagicMock
from social.models import Node
from social.utils.network import make_authenticated_request, get_node_for_url

class NetworkUtilsTestCase(TestCase):
    '''
    Tests for User Story: "As a node admin, I want to be able to connect 
    to remote nodes by entering only the URL of the remote node, 
    a username, and a password, so that I don't have to edit code. ⧟ Part 3-5 only."
    '''
    def setUp(self):
        # Setup an active and approved Node in our test database
        self.node = Node.objects.create(
            host="http://remote.test",
            api_base="http://remote.test/api/",
            display_name="Remote Node",
            is_active=True,
            is_approved=True,
            outbound_username="test_outbound_user",
            outbound_password="test_outbound_pass"
        )
        
        # Setup an inactive Node to ensure we don't match it
        self.inactive_node = Node.objects.create(
            host="http://inactive.test",
            api_base="http://inactive.test/api/",
            is_active=False,
            is_approved=True,
            outbound_username="bad",
            outbound_password="bad"
        )

    def test_get_node_for_url_matches_host(self):
        # Should match exact host
        node = get_node_for_url("http://remote.test")
        self.assertEqual(node, self.node)

    def test_get_node_for_url_matches_api_base(self):
        # Should match a long URL extending from the API base
        node = get_node_for_url("http://remote.test/api/authors/123/inbox/")
        self.assertEqual(node, self.node)
        
    def test_get_node_ignores_inactive(self):
        # Should return None for inactive nodes
        node = get_node_for_url("http://inactive.test/api/")
        self.assertIsNone(node)

    @patch("social.utils.network.requests.request")
    def test_make_authenticated_request_attaches_credentials(self, mock_request):
        # Create a mock response to return so we don't actually hit the network
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_request.return_value = mock_response

        # Execute the function we want to test
        url = "http://remote.test/api/posts/"
        response = make_authenticated_request("GET", url)

        # Verify that requests.request was called exactly ONCE with the CORRECT Basic Auth tuple!
        mock_request.assert_called_once_with(
            "GET", 
            url, 
            auth=("test_outbound_user", "test_outbound_pass"), 
            timeout=10
        )
        self.assertEqual(response.status_code, 200)

    @patch("social.utils.network.requests.request")
    def test_make_authenticated_request_no_node(self, mock_request):
        # Execute with a random unknown URL
        url = "http://unknown.domain/api/posts/"
        make_authenticated_request("GET", url)

        # Verify that NO auth parameters are passed when a node lookup fails
        mock_request.assert_called_once_with("GET", url, timeout=10)
