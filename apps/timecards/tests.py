from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from datetime import timedelta
from unittest.mock import patch
from .models import TimeCard

User = get_user_model()

class TimeCardModelTests(TestCase):
    """Test the TimeCard model."""
    
    def setUp(self):
        """Set up test data."""
        self.employee = User.objects.create_user(
            email='employee@example.com',
            username='employee',
            first_name='Employee',
            last_name='User',
            password='testpass123'
        )
    
    def test_create_timecard(self):
        """Test creating a time card."""
        timecard = TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.now(),
            notes='Test time card'
        )
        
        self.assertEqual(timecard.employee, self.employee)
        self.assertIsNotNone(timecard.clock_in_at)
        self.assertIsNone(timecard.clock_out_at)
        self.assertTrue(timecard.is_active)
        self.assertEqual(timecard.worked_minutes, 0)
    
    def test_timecard_clock_out(self):
        """Test clocking out a time card."""
        clock_in_time = timezone.now()
        timecard = TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=clock_in_time
        )
        
        # Clock out after 2 hours
        clock_out_time = clock_in_time + timedelta(hours=2)
        timecard.clock_out_at = clock_out_time
        timecard.save()
        
        self.assertFalse(timecard.is_active)
        self.assertEqual(timecard.worked_minutes, 120)  # 2 hours * 60 minutes
        self.assertEqual(timecard.worked_hours, 2.0)
    
    def test_timecard_validation_overlap(self):
        """Test validation for overlapping time cards."""
        clock_in_time = timezone.now()
        
        # Create first time card
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=clock_in_time,
            clock_out_at=clock_in_time + timedelta(hours=2)
        )
        
        # Try to create overlapping time card
        overlapping_timecard = TimeCard(
            employee=self.employee,
            clock_in_at=clock_in_time + timedelta(hours=1),
            clock_out_at=clock_in_time + timedelta(hours=3)
        )
        
        with self.assertRaises(Exception):  # Should raise ValidationError
            overlapping_timecard.save()
    
    def test_can_clock_in(self):
        """Test can_clock_in method."""
        # Initially can clock in
        self.assertTrue(TimeCard.can_clock_in(self.employee))
        
        # After clocking in, cannot clock in again
        TimeCard.clock_in_employee(self.employee)
        self.assertFalse(TimeCard.can_clock_in(self.employee))
        
        # After clocking out, can clock in again
        active_timecard = TimeCard.get_active_timecard(self.employee)
        active_timecard.clock_out()
        self.assertTrue(TimeCard.can_clock_in(self.employee))
    
    def test_can_clock_out(self):
        """Test can_clock_out method."""
        # Initially cannot clock out
        self.assertFalse(TimeCard.can_clock_out(self.employee))
        
        # After clocking in, can clock out
        TimeCard.clock_in_employee(self.employee)
        self.assertTrue(TimeCard.can_clock_out(self.employee))
        
        # After clocking out, cannot clock out again
        active_timecard = TimeCard.get_active_timecard(self.employee)
        active_timecard.clock_out()
        self.assertFalse(TimeCard.can_clock_out(self.employee))
    
    def test_daily_total(self):
        """Test daily total calculation."""
        test_date = timezone.now().date()
        
        # Create time cards for the day
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.make_aware(test_date.replace(hour=9, minute=0)),
            clock_out_at=timezone.make_aware(test_date.replace(hour=12, minute=0))
        )
        
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.make_aware(test_date.replace(hour=13, minute=0)),
            clock_out_at=timezone.make_aware(test_date.replace(hour=17, minute=0))
        )
        
        total = TimeCard.get_daily_total(self.employee, test_date)
        self.assertEqual(total, 480)  # 7 hours = 420 minutes
    
    def test_weekly_total(self):
        """Test weekly total calculation."""
        start_date = timezone.now().date()
        
        # Create time cards for the week
        for i in range(5):  # 5 days of work
            work_date = start_date + timedelta(days=i)
            TimeCard.objects.create(
                employee=self.employee,
                clock_in_at=timezone.make_aware(work_date.replace(hour=9, minute=0)),
                clock_out_at=timezone.make_aware(work_date.replace(hour=17, minute=0))
            )
        
        total = TimeCard.get_weekly_total(self.employee, start_date)
        self.assertEqual(total, 2000)  # 5 days * 8 hours * 60 minutes


class TimeCardAPITests(APITestCase):
    """Test TimeCard API endpoints."""
    
    def setUp(self):
        """Set up test data."""
        self.employee = User.objects.create_user(
            email='employee@example.com',
            username='employee',
            password='testpass123'
        )
        
        self.manager = User.objects.create_user(
            email='manager@example.com',
            username='manager',
            password='testpass123',
            role=User.Role.MANAGER
        )
        
        self.admin = User.objects.create_user(
            email='admin@example.com',
            username='admin',
            password='testpass123',
            role=User.Role.ADMIN
        )
    
    def test_clock_in_employee(self):
        """Test employee clocking in."""
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('timecards:clock-in')
        response = self.client.post(url, {'notes': 'Starting work'}, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('timecard', response.data)
        self.assertTrue(response.data['timecard']['is_active'])
    
    def test_clock_in_twice(self):
        """Test that employee cannot clock in twice."""
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        # Clock in first time
        url = reverse('timecards:clock-in')
        self.client.post(url, format='json')
        
        # Try to clock in again
        response = self.client.post(url, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('already have an active time card', str(response.data))
    
    def test_clock_out_employee(self):
        """Test employee clocking out."""
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        # First clock in
        clock_in_url = reverse('timecards:clock-in')
        self.client.post(clock_in_url, format='json')
        
        # Then clock out
        clock_out_url = reverse('timecards:clock-out')
        response = self.client.post(clock_out_url, {'notes': 'Finished work'}, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('timecard', response.data)
        self.assertFalse(response.data['timecard']['is_active'])
    
    def test_clock_out_without_clock_in(self):
        """Test that employee cannot clock out without clocking in."""
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('timecards:clock-out')
        response = self.client.post(url, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('do not have an active time card', str(response.data))
    
    def test_my_timecards(self):
        """Test getting user's own time cards."""
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        # Create some time cards
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.now() - timedelta(hours=4),
            clock_out_at=timezone.now() - timedelta(hours=2)
        )
        
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.now() - timedelta(hours=1)
        )
        
        url = reverse('timecards:my-timecards')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
    
    def test_active_timecard(self):
        """Test getting active time card."""
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        # Clock in
        TimeCard.clock_in_employee(self.employee)
        
        url = reverse('timecards:active-timecard')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['is_active'])
    
    def test_active_timecard_none(self):
        """Test getting active time card when none exists."""
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('timecards:active-timecard')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    
    def test_timecard_list_employee(self):
        """Test that employee can only see their own time cards."""
        other_employee = User.objects.create_user(
            email='other@example.com',
            username='other',
            password='testpass123'
        )
        
        # Create time cards for both employees
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.now()
        )
        
        TimeCard.objects.create(
            employee=other_employee,
            clock_in_at=timezone.now()
        )
        
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('timecards:timecard-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # Should only see their own
        self.assertEqual(response.data[0]['employee_email'], 'employee@example.com')
    
    def test_timecard_list_manager(self):
        """Test that manager can see employee time cards."""
        employee = User.objects.create_user(
            email='emp@example.com',
            username='emp',
            password='testpass123'
        )
        
        # Create time cards
        TimeCard.objects.create(
            employee=employee,
            clock_in_at=timezone.now()
        )
        
        TimeCard.objects.create(
            employee=self.manager,
            clock_in_at=timezone.now()
        )
        
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('timecards:timecard-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # Should only see employee time cards
        self.assertEqual(response.data[0]['employee_email'], 'emp@example.com')
    
    def test_timecard_list_admin(self):
        """Test that admin can see all time cards."""
        employee = User.objects.create_user(
            email='emp@example.com',
            username='emp',
            password='testpass123'
        )
        
        # Create time cards
        TimeCard.objects.create(
            employee=employee,
            clock_in_at=timezone.now()
        )
        
        TimeCard.objects.create(
            employee=self.manager,
            clock_in_at=timezone.now()
        )
        
        refresh = RefreshToken.for_user(self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('timecards:timecard-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)  # Should see all time cards
    
    def test_timecard_stats_employee(self):
        """Test time card stats for employee."""
        # Create some time cards
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.now() - timedelta(hours=4),
            clock_out_at=timezone.now() - timedelta(hours=2),
            worked_minutes=120
        )
        
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.now() - timedelta(hours=1)
        )
        
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('timecards:timecard-stats')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_sessions'], 2)
        self.assertEqual(response.data['completed_sessions'], 1)
        self.assertEqual(response.data['active_sessions'], 1)
        self.assertEqual(response.data['total_minutes'], 120)
        self.assertEqual(response.data['total_hours'], 2.0)
    
    def test_timecard_filters(self):
        """Test time card filtering."""
        # Create time cards with different dates
        today = timezone.now().date()
        yesterday = today - timedelta(days=1)
        
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.make_aware(yesterday.replace(hour=9, minute=0)),
            clock_out_at=timezone.make_aware(yesterday.replace(hour=17, minute=0))
        )
        
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.make_aware(today.replace(hour=9, minute=0)),
            clock_out_at=timezone.make_aware(today.replace(hour=17, minute=0))
        )
        
        refresh = RefreshToken.for_user(self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        # Test date filtering
        url = reverse('timecards:timecard-list')
        response = self.client.get(url, {'start_date': today.isoformat()})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # Only today's time card
        
        # Test active filter
        active_timecard = TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.now()
        )
        
        response = self.client.get(url, {'is_active': 'true'})
        self.assertEqual(len(response.data), 1)  # Only the active one
        self.assertTrue(response.data[0]['is_active'])
