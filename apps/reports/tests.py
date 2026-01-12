from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from datetime import timedelta, date
from apps.timecards.models import TimeCard

User = get_user_model()

class ReportTests(APITestCase):
    """Test report endpoints."""
    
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
        
        # Create some test time cards
        self.create_test_timecards()
    
    def create_test_timecards(self):
        """Create test time cards for reporting."""
        today = timezone.now().date()
        yesterday = today - timedelta(days=1)
        
        # Employee time cards
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.make_aware(today.replace(hour=9, minute=0)),
            clock_out_at=timezone.make_aware(today.replace(hour=12, minute=0)),
            worked_minutes=180
        )
        
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.make_aware(today.replace(hour=13, minute=0)),
            clock_out_at=timezone.make_aware(today.replace(hour=17, minute=0)),
            worked_minutes=240
        )
        
        TimeCard.objects.create(
            employee=self.employee,
            clock_in_at=timezone.make_aware(yesterday.replace(hour=9, minute=0)),
            clock_out_at=timezone.make_aware(yesterday.replace(hour=17, minute=0)),
            worked_minutes=480
        )
    
    def test_daily_report_employee(self):
        """Test daily report for employee."""
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        url = reverse('reports:daily-report')
        response = self.client.get(url, {'date': today.isoformat()})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)  # 2 time cards today
    
    def test_daily_report_manager(self):
        """Test daily report for manager."""
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        url = reverse('reports:daily-report')
        response = self.client.get(url, {'date': today.isoformat()})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)  # Should see employee time cards
    
    def test_daily_report_admin(self):
        """Test daily report for admin."""
        refresh = RefreshToken.for_user(self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        url = reverse('reports:daily-report')
        response = self.client.get(url, {'date': today.isoformat()})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)  # Should see all time cards
    
    def test_daily_summary(self):
        """Test daily summary report."""
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        url = reverse('reports:daily-summary')
        response = self.client.get(url, {'date': today.isoformat()})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_minutes'], 420)  # 180 + 240
        self.assertEqual(response.data['total_hours'], 7.0)
        self.assertEqual(response.data['sessions_count'], 2)
        self.assertEqual(response.data['employees_worked'], 1)
    
    def test_weekly_report(self):
        """Test weekly report."""
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        week_start = today - timedelta(days=today.weekday())
        url = reverse('reports:weekly-report')
        response = self.client.get(url, {'start_date': week_start.isoformat()})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # 1 employee in report
        self.assertEqual(response.data[0]['total_minutes'], 900)  # 180 + 240 + 480
        self.assertEqual(response.data[0]['total_hours'], 15.0)
        self.assertEqual(response.data[0]['days_worked'], 2)
    
    def test_weekly_summary(self):
        """Test weekly summary report."""
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        week_start = today - timedelta(days=today.weekday())
        url = reverse('reports:weekly-summary')
        response = self.client.get(url, {'start_date': week_start.isoformat()})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_minutes'], 900)
        self.assertEqual(response.data['total_hours'], 15.0)
        self.assertEqual(response.data['employees_worked'], 1)
        self.assertEqual(response.data['total_sessions'], 3)
    
    def test_employee_report(self):
        """Test employee-specific report."""
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        start_date = today - timedelta(days=7)
        end_date = today
        
        url = reverse('reports:employee-report')
        response = self.client.get(url, {
            'employee_id': self.employee.id,
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat()
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_minutes'], 900)
        self.assertEqual(response.data['total_hours'], 15.0)
        self.assertEqual(response.data['days_worked'], 2)
        self.assertEqual(response.data['sessions_count'], 3)
    
    def test_team_report(self):
        """Test team report."""
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        start_date = today - timedelta(days=7)
        end_date = today
        
        url = reverse('reports:team-report')
        response = self.client.get(url, {
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat()
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_employees'], 1)
        self.assertEqual(response.data['employees_with_timecards'], 1)
        self.assertEqual(response.data['total_minutes'], 900)
        self.assertEqual(response.data['total_hours'], 15.0)
        self.assertEqual(len(response.data['employee_breakdown']), 1)
    
    def test_employee_cannot_access_reports(self):
        """Test that employee cannot access reports."""
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('reports:daily-report')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_report_with_invalid_date(self):
        """Test report with invalid date format."""
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('reports:daily-report')
        response = self.client.get(url, {'date': 'invalid-date'})
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Invalid date format', str(response.data))
    
    def test_employee_report_missing_dates(self):
        """Test employee report without required dates."""
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('reports:employee-report')
        response = self.client.get(url, {'employee_id': self.employee.id})
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('start_date and end_date are required', str(response.data))
    
    def test_employee_report_nonexistent_user(self):
        """Test employee report for non-existent user."""
        refresh = RefreshToken.for_user(self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        url = reverse('reports:employee-report')
        response = self.client.get(url, {
            'employee_id': 99999,  # Non-existent ID
            'start_date': (today - timedelta(days=7)).isoformat(),
            'end_date': today.isoformat()
        })
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn('Employee not found', str(response.data))
    
    def test_report_date_filtering(self):
        """Test date filtering in reports."""
        refresh = RefreshToken.for_user(self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        yesterday = today - timedelta(days=1)
        
        # Test filtering for yesterday only
        url = reverse('reports:daily-report')
        response = self.client.get(url, {'date': yesterday.isoformat()})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)  # Only yesterday's time card
        self.assertEqual(response.data[0]['worked_minutes'], 480)
    
    def test_weekly_report_date_range(self):
        """Test weekly report with specific date range."""
        refresh = RefreshToken.for_user(self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        # Test with a specific week
        test_date = date(2024, 1, 1)  # Monday
        url = reverse('reports:weekly-report')
        response = self.client.get(url, {'start_date': test_date.isoformat()})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should handle dates outside our test data gracefully
        self.assertIsInstance(response.data, list)
    
    def test_team_report_permissions(self):
        """Test team report permissions."""
        # Employee should not be able to access team reports
        refresh = RefreshToken.for_user(self.employee)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        url = reverse('reports:team-report')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        
        # Manager should be able to access team reports
        refresh = RefreshToken.for_user(self.manager)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        start_date = today - timedelta(days=7)
        end_date = today
        
        response = self.client.get(url, {
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat()
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_report_statistics_accuracy(self):
        """Test accuracy of report statistics."""
        refresh = RefreshToken.for_user(self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        
        today = timezone.now().date()
        url = reverse('reports:daily-summary')
        response = self.client.get(url, {'date': today.isoformat()})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify calculations are correct
        expected_total = 420  # 180 + 240 minutes
        expected_hours = 7.0
        expected_sessions = 2
        
        self.assertEqual(response.data['total_minutes'], expected_total)
        self.assertEqual(response.data['total_hours'], expected_hours)
        self.assertEqual(response.data['sessions_count'], expected_sessions)
        self.assertEqual(response.data['employees_worked'], 1)
