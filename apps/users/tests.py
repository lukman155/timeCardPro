from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()

class UserModelTests(TestCase):
    """Test the custom User model."""
    
    def test_create_user(self):
        """Test creating a regular user."""
        user = User.objects.create_user(
            email='test@example.com',
            username='testuser',
            first_name='Test',
            last_name='User',
            password='testpass123'
        )
        
        self.assertEqual(user.email, 'test@example.com')
        self.assertEqual(user.username, 'testuser')
        self.assertEqual(user.role, User.Role.EMPLOYEE)
        self.assertTrue(user.check_password('testpass123'))
    
    def test_create_manager(self):
        """Test creating a manager user."""
        manager = User.objects.create_user(
            email='manager@example.com',
            username='manager',
            first_name='Manager',
            last_name='User',
            password='managerpass123',
            role=User.Role.MANAGER
        )
        
        self.assertEqual(manager.role, User.Role.MANAGER)
        self.assertTrue(manager.is_manager)
        self.assertFalse(manager.is_admin)
    
    def test_create_admin(self):
        """Test creating an admin user."""
        admin = User.objects.create_user(
            email='admin@example.com',
            username='admin',
            first_name='Admin',
            last_name='User',
            password='adminpass123',
            role=User.Role.ADMIN
        )
        
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(admin.is_admin)
    
    def test_user_properties(self):
        """Test user role properties."""
        employee = User.objects.create_user(
            email='emp@example.com',
            username='emp',
            password='testpass123'
        )
        
        self.assertTrue(employee.is_employee)
        self.assertFalse(employee.is_manager)
        self.assertFalse(employee.is_admin)
        self.assertFalse(employee.can_view_reports())
        
        manager = User.objects.create_user(
            email='mgr@example.com',
            username='mgr',
            password='testpass123',
            role=User.Role.MANAGER
        )
        
        self.assertFalse(manager.is_employee)
        self.assertTrue(manager.is_manager)
        self.assertFalse(manager.is_admin)
        self.assertTrue(manager.can_view_reports())
    
    def test_user_permissions(self):
        """Test user permission methods."""
        admin = User.objects.create_user(
            email='admin@example.com',
            username='admin',
            password='testpass123',
            role=User.Role.ADMIN
        )
        
        manager = User.objects.create_user(
            email='manager@example.com',
            username='manager',
            password='testpass123',
            role=User.Role.MANAGER
        )
        
        employee = User.objects.create_user(
            email='emp@example.com',
            username='emp',
            password='testpass123'
        )
        
        # Admin can manage anyone
        self.assertTrue(admin.can_manage_user(manager))
        self.assertTrue(admin.can_manage_user(employee))
        
        # Manager can only manage employees
        self.assertFalse(manager.can_manage_user(admin))
        self.assertFalse(manager.can_manage_user(manager))
        self.assertTrue(manager.can_manage_user(employee))
        
        # Employee can only manage themselves
        self.assertFalse(employee.can_manage_user(admin))
        self.assertFalse(employee.can_manage_user(manager))
        self.assertTrue(employee.can_manage_user(employee))


class AuthenticationTests(APITestCase):
    """Test authentication endpoints."""
    
    def setUp(self):
        """Set up test data."""
        self.user_data = {
            'email': 'test@example.com',
            'username': 'testuser',
            'first_name': 'Test',
            'last_name': 'User',
            'password': 'testpass123',
            'password_confirm': 'testpass123'
        }
    
    def test_user_registration(self):
        """Test user registration."""
        url = reverse('users:register')
        response = self.client.post(url, self.user_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('user', response.data)
        self.assertIn('tokens', response.data)
        
        # Verify user was created
        user = User.objects.get(email='test@example.com')
        self.assertEqual(user.username, 'testuser')
    
    def test_registration_password_mismatch(self):
        """Test registration with password mismatch."""
        data = self.user_data.copy()
        data['password_confirm'] = 'different'
        
        url = reverse('users:register')
        response = self.client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Passwords don't match", str(response.data))
    
    def test_user_login(self):
        """Test user login."""
        # First create a user
        user = User.objects.create_user(
            email='test@example.com',
            username='testuser',
            password='testpass123'
        )
        
        login_data = {
            'email': 'test@example.com',
            'password': 'testpass123'
        }
        
        url = reverse('users:login')
        response = self.client.post(url, login_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('user', response.data)
        self.assertIn('tokens', response.data)
        self.assertIn('access', response.data['tokens'])
        self.assertIn('refresh', response.data['tokens'])
    
    def test_login_invalid_credentials(self):
        """Test login with invalid credentials."""
        login_data = {
            'email': 'test@example.com',
            'password': 'wrongpassword'
        }
        
        url = reverse('users:login')
        response = self.client.post(url, login_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_logout(self):
        """Test user logout."""
        user = User.objects.create_user(
            email='test@example.com',
            username='testuser',
            password='testpass123'
        )
        
        # Login first
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        # Then logout
        url = reverse('users:logout')
        response = self.client.post(url, {'refresh_token': str(refresh)}, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_protected_endpoint_without_auth(self):
        """Test accessing protected endpoint without authentication."""
        url = reverse('users:profile')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_protected_endpoint_with_auth(self):
        """Test accessing protected endpoint with authentication."""
        user = User.objects.create_user(
            email='test@example.com',
            username='testuser',
            password='testpass123'
        )
        
        # Get token
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('users:profile')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['email'], 'test@example.com')


class UserPermissionTests(APITestCase):
    """Test user permissions."""
    
    def setUp(self):
        """Set up test users."""
        self.admin = User.objects.create_user(
            email='admin@example.com',
            username='admin',
            password='testpass123',
            role=User.Role.ADMIN
        )
        
        self.manager = User.objects.create_user(
            email='manager@example.com',
            username='manager',
            password='testpass123',
            role=User.Role.MANAGER
        )
        
        self.employee = User.objects.create_user(
            email='employee@example.com',
            username='employee',
            password='testpass123'
        )
    
    def test_employee_cannot_access_user_list(self):
        """Test that employee cannot access user list."""
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('users:user-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_manager_can_access_user_list(self):
        """Test that manager can access user list."""
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('users:user-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_admin_can_access_user_list(self):
        """Test that admin can access user list."""
        refresh = RefreshToken.for_user(self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('users:user-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_user_stats_permission(self):
        """Test user stats permissions."""
        # Employee should not be able to access stats
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('users:user-stats')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # Manager should be able to access stats
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('users:user-stats')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
