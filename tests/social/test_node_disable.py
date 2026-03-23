import uuid
from django.test import TestCase
from django.contrib.auth.models import User
from social.models import Node


class NodeDisableTests(TestCase):
    """
    Tests for US 58: As a node admin, I can disable the node to node interfaces for connections that I no longer want, in case another node goes bad.
    """

    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            username='admin',
            email='admin@test.com',
            password='adminpass123'
        )
        
        self.test_node = Node.objects.create(
            id=uuid.uuid4(),
            host='http://test-node.com',
            api_base='http://test-node.com/api/',
            display_name='Test Node',
            is_active=True,
            is_approved=True,
            outbound_username='test_user',
            outbound_password='test_pass'
        )

    def test_node_can_be_disabled(self):
        """
        node can be disabled by setting is_active=False
        """
        
        # initially active
        self.assertTrue(self.test_node.is_active)
        
        # disable the node
        self.test_node.is_active = False
        self.test_node.save()
        
        # verify disabled
        self.test_node.refresh_from_db()
        self.assertFalse(self.test_node.is_active)

    def test_node_can_be_enabled_after_disabled(self):
        """
        node can be re-enabled after being disabled
        """
        
        # disable 
        self.test_node.is_active = False
        self.test_node.save()
        self.assertFalse(self.test_node.is_active)
        
        # enable again
        self.test_node.is_active = True
        self.test_node.save()
        
        # verify enabled
        self.test_node.refresh_from_db()
        self.assertTrue(self.test_node.is_active)

    def test_disabled_nodes_excluded_from_active_query(self):
        """
        disabled nodes should not be returned when querying active nodes
        """
        
        # create a second active node
        active_node = Node.objects.create(
            id=uuid.uuid4(),
            host='http://active-node.com',
            api_base='http://active-node.com/api/',
            display_name='Active Node',
            is_active=True,
            is_approved=True,
            outbound_username='user',
            outbound_password='pass'
        )
        
        # disable the first node
        self.test_node.is_active = False
        self.test_node.save()
        
        # query active nodes
        active_nodes = Node.objects.filter(is_active=True)
        
        self.assertEqual(active_nodes.count(), 1)
        self.assertEqual(active_nodes.first().id, active_node.id)
        self.assertNotIn(self.test_node.id, [n.id for n in active_nodes])

    def test_disabled_node_can_be_found_by_id(self):
        """
        disabled nodes can still be retrieved by ID - but not in active queries
        """
        
        # disable node
        self.test_node.is_active = False
        self.test_node.save()
        
        # can find by ID
        found_node = Node.objects.get(id=self.test_node.id)
        self.assertEqual(found_node.id, self.test_node.id)
        self.assertFalse(found_node.is_active)