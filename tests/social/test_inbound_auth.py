import base64

from django.test import TestCase, RequestFactory
from rest_framework.exceptions import AuthenticationFailed
from social.models import Node
from social.authentication import NodeAuthentication

class NodeAuthenticationTestCase(TestCase):
    '''
    Test for user story: "As a node admin, I can prevent nodes from connecting 
    to my node if they don't have a valid username and password. ⧟ Part 3-5 only."
    '''
    def setUp(self):
        self.factory = RequestFactory()
        self.auth = NodeAuthentication()
        
        self.node = Node.objects.create(
            host="http://remote.test",
            api_base="http://remote.test/api/",
            display_name="Valid Remote Node",
            is_active=True,
            is_approved=True,
            inbound_username="valid_node",
            inbound_password="valid_password"
        )
        
        # An unapproved node
        self.unapproved_node = Node.objects.create(
            host="http://unapproved.test",
            api_base="http://unapproved.test/api/",
            is_active=True,
            is_approved=False,
            inbound_username="bad_node",
            inbound_password="bad_password"
        )

    def _get_basic_auth_header(self, username, password):
        credentials = f"{username}:{password}"
        encoded_credentials = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')
        return f"Basic {encoded_credentials}"

    def test_missing_auth_header_returns_none(self):
        request = self.factory.get('/api/posts/')
        result = self.auth.authenticate(request)
        self.assertIsNone(result)

    def test_invalid_auth_header_format_returns_none(self):
        request = self.factory.get('/api/posts/', HTTP_AUTHORIZATION='Bearer token')
        result = self.auth.authenticate(request)
        self.assertIsNone(result)

    def test_invalid_base64_raises_exception(self):
        request = self.factory.get('/api/posts/', HTTP_AUTHORIZATION='Basic !@#$%^&*()')
        with self.assertRaises(AuthenticationFailed):
            self.auth.authenticate(request)

    def test_valid_node_credentials_authenticates(self):
        auth_header = self._get_basic_auth_header("valid_node", "valid_password")
        request = self.factory.get('/api/posts/', HTTP_AUTHORIZATION=auth_header)
        
        result = self.auth.authenticate(request)
        self.assertIsNotNone(result)
        
        user, token = result
        self.assertTrue(user.is_authenticated)
        self.assertFalse(user.is_anonymous)
        self.assertIsNone(user.id)
        self.assertEqual(token, self.node)

    def test_unapproved_node_credentials_returns_none(self):
        auth_header = self._get_basic_auth_header("bad_node", "bad_password")
        request = self.factory.get('/api/posts/', HTTP_AUTHORIZATION=auth_header)
        
        result = self.auth.authenticate(request)
        
        # It should return None so DRF's BasicAuthentication can try to authenticate it as a normal User
        self.assertIsNone(result)
        
    def test_wrong_password_returns_none(self):
        auth_header = self._get_basic_auth_header("valid_node", "wrong_password")
        request = self.factory.get('/api/posts/', HTTP_AUTHORIZATION=auth_header)
        
        result = self.auth.authenticate(request)
        self.assertIsNone(result)
