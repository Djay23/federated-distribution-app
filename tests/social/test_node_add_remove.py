import uuid
from django.test import TestCase
from django.db import IntegrityError
from django.contrib.auth.models import User
from social.models import Node


class NodeAddRemoveTests(TestCase):
    """
    Tests for Node Management User Stories:
    - as a node admin, I want to be able to add nodes to share with
    - as a node admin, I want to be able to remove nodes and stop sharing with them
    """

    def setUp(self):
        """
        Set up test data
        """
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

    def test_admin_can_add_node(self):
        """
        admin can add a new node to share with
        """
        
        # init count is 1 bc initial test node
        initial_count = Node.objects.count()
        self.assertEqual(initial_count, 1)
        
        # add a new node
        new_node = Node.objects.create(
            id=uuid.uuid4(),
            host='http://new-node.com',
            api_base='http://new-node.com/api/',
            display_name='New Node',
            is_active=True,
            is_approved=True,
            outbound_username='new_user',
            outbound_password='new_pass'
        )
        
        # verify node was added
        self.assertEqual(Node.objects.count(), 2)
        self.assertTrue(Node.objects.filter(host='http://new-node.com').exists())
        self.assertEqual(new_node.display_name, 'New Node')
        self.assertTrue(new_node.is_active)

    def test_added_node_has_correct_fields(self):
        """
        added node should have all required fields properly set
        """
        
        node_data = {
            'host': 'http://example-node.com',
            'api_base': 'http://example-node.com/api/',
            'display_name': 'Example Node',
            'is_active': True,
            'is_approved': True,
            'outbound_username': 'example_user',
            'outbound_password': 'example_pass'
        }
        
        node = Node.objects.create(**node_data)
        
        # verify all fields were saved correctly
        self.assertEqual(node.host, 'http://example-node.com')
        self.assertEqual(node.api_base, 'http://example-node.com/api/')
        self.assertEqual(node.display_name, 'Example Node')
        self.assertTrue(node.is_active)
        self.assertTrue(node.is_approved)
        self.assertEqual(node.outbound_username, 'example_user')
        self.assertEqual(node.outbound_password, 'example_pass')
        self.assertIsNotNone(node.created_at)

    def test_multiple_nodes_can_be_added(self):
        """
        multiple nodes can be added to share with
        """
        
        # add 3 nodes
        for i in range(3):
            Node.objects.create(
                id=uuid.uuid4(),
                host=f'http://node-{i}.com',
                api_base=f'http://node-{i}.com/api/',
                display_name=f'Node {i}',
                is_active=True,
                is_approved=True
            )
        
        # verify all were added
        self.assertEqual(Node.objects.count(), 4)  # count should be 4
        self.assertTrue(Node.objects.filter(host='http://node-0.com').exists())
        self.assertTrue(Node.objects.filter(host='http://node-1.com').exists())
        self.assertTrue(Node.objects.filter(host='http://node-2.com').exists())

    def test_admin_can_remove_node(self):
        """
        admin can remove a node and stop sharing with it
        """
        
        # verify node exists initially (test)
        self.assertTrue(Node.objects.filter(id=self.test_node.id).exists())
        self.assertEqual(Node.objects.count(), 1)
        
        # remove the node
        self.test_node.delete()
        
        # verify node is removed
        self.assertEqual(Node.objects.count(), 0) # count is 0
        self.assertFalse(Node.objects.filter(id=self.test_node.id).exists())

    def test_removed_node_no_longer_in_active_query(self):
        """
        removed node should not appear in any queries
        """
        
        # add a second node
        second_node = Node.objects.create(
            id=uuid.uuid4(),
            host='http://second-node.com',
            api_base='http://second-node.com/api/',
            display_name='Second Node',
            is_active=True,
            is_approved=True
        )
        
        # remove first node
        self.test_node.delete()
        
        # query all nodes which should only get second node
        all_nodes = Node.objects.all()
        self.assertEqual(all_nodes.count(), 1)
        self.assertEqual(all_nodes.first().id, second_node.id)
        
        # query active nodes which also should only get second node
        active_nodes = Node.objects.filter(is_active=True)
        self.assertEqual(active_nodes.count(), 1)
        self.assertEqual(active_nodes.first().id, second_node.id)

    def test_remove_nonexistent_node_does_nothing(self):
        """
        trying to remove a nonexistent node should not cause errors
        """
        
        # create a fake ID
        fake_id = uuid.uuid4()
        
        # try to get and delete 
        with self.assertRaises(Node.DoesNotExist):
            Node.objects.get(id=fake_id).delete()
        
        # original node still exists
        self.assertTrue(Node.objects.filter(id=self.test_node.id).exists())

    def test_removed_node_not_in_active_query(self):
        """
        removed node should not be in active query"""
        
        # add a second node
        Node.objects.create(
            id=uuid.uuid4(),
            host='http://keep-node.com',
            api_base='http://keep-node.com/api/',
            display_name='Keep Node',
            is_active=True,
            is_approved=True
        )
        
        # remove the test node
        self.test_node.delete()
        
        # query active nodes 
        active_nodes = Node.objects.filter(is_active=True)
        
        # verify removed node is not included
        self.assertEqual(active_nodes.count(), 1)
        self.assertEqual(active_nodes.first().host, 'http://keep-node.com')
        self.assertFalse(active_nodes.filter(id=self.test_node.id).exists())

    def test_remove_all_nodes(self):
        """
        admin can remove all nodes
        """
        
        # add more nodes
        Node.objects.create(
            id=uuid.uuid4(),
            host='http://node-a.com',
            api_base='http://node-a.com/api/',
            display_name='Node A'
        )
        Node.objects.create(
            id=uuid.uuid4(),
            host='http://node-b.com',
            api_base='http://node-b.com/api/',
            display_name='Node B'
        )
        
        # initial count should be 3 
        self.assertEqual(Node.objects.count(), 3)
        
        # remove all nodes
        Node.objects.all().delete()
        
        # verify all are gone
        self.assertEqual(Node.objects.count(), 0)

    def test_add_then_remove_node(self):
        """
        admin can add a node then remove it
        """
        
        # add a new node
        new_node = Node.objects.create(
            id=uuid.uuid4(),
            host='http://temp-node.com',
            api_base='http://temp-node.com/api/',
            display_name='Temp Node',
            is_active=True,
            is_approved=True
        )
        
        # verify it was added
        self.assertTrue(Node.objects.filter(id=new_node.id).exists())
        self.assertEqual(Node.objects.count(), 2)
        
        # remove it
        new_node.delete()
        
        # verify it's gone
        self.assertFalse(Node.objects.filter(id=new_node.id).exists())
        self.assertEqual(Node.objects.count(), 1)
        self.assertTrue(Node.objects.filter(id=self.test_node.id).exists())

    def test_removed_node_can_be_added_again(self):
        """
        after removal, a node can be added again
        """
        
        # remove the test node
        self.test_node.delete()
        self.assertEqual(Node.objects.count(), 0)
        
        # add a new node (identical to test)
        new_node = Node.objects.create(
            id=uuid.uuid4(),
            host='http://test-node.com',  
            api_base='http://test-node.com/api/',
            display_name='Re-added Node',
            is_active=True,
            is_approved=True,
            outbound_username='new_user',
            outbound_password='new_pass'
        )
        
        # verify it was added
        self.assertEqual(Node.objects.count(), 1)
        self.assertEqual(new_node.host, 'http://test-node.com')
        self.assertEqual(new_node.display_name, 'Re-added Node')