from rest_framework import serializers
from datetime import date, timedelta
from django.db.models import Sum, Count, Avg, Min, Max
from apps.timecards.models import TimeCard
from apps.users.serializers import UserListSerializer

class DailyReportSerializer(serializers.Serializer):
    """Serializer for daily time card reports."""
    
    date = serializers.DateField()
    employee_id = serializers.IntegerField()
    employee_name = serializers.CharField()
    employee_email = serializers.EmailField()
    clock_in_time = serializers.DateTimeField()
    clock_out_time = serializers.DateTimeField(allow_null=True)
    worked_minutes = serializers.IntegerField()
    worked_hours = serializers.FloatField()
    notes = serializers.CharField(allow_blank=True)
    is_active = serializers.BooleanField()
    
class DailySummarySerializer(serializers.Serializer):
    """Serializer for daily summary reports."""
    
    date = serializers.DateField()
    total_minutes = serializers.IntegerField()
    total_hours = serializers.FloatField()
    sessions_count = serializers.IntegerField()
    first_clock_in = serializers.DateTimeField()
    last_clock_out = serializers.DateTimeField(allow_null=True)
    active_sessions = serializers.IntegerField()
    employees_worked = serializers.IntegerField()
    
    def get_employees_worked(self, obj):
        return obj.get('employees_worked', 0)

class WeeklyReportSerializer(serializers.Serializer):
    """Serializer for weekly reports."""
    
    week_start = serializers.DateField()
    week_end = serializers.DateField()
    employee_id = serializers.IntegerField()
    employee_name = serializers.CharField()
    employee_email = serializers.EmailField()
    total_minutes = serializers.IntegerField()
    total_hours = serializers.FloatField()
    days_worked = serializers.IntegerField()
    sessions_count = serializers.IntegerField()
    average_daily_hours = serializers.FloatField()
    average_session_hours = serializers.FloatField()
    
class WeeklySummarySerializer(serializers.Serializer):
    """Serializer for weekly summary reports."""
    
    week_start = serializers.DateField()
    week_end = serializers.DateField()
    total_minutes = serializers.IntegerField()
    total_hours = serializers.FloatField()
    days_in_week = serializers.IntegerField()
    employees_worked = serializers.IntegerField()
    total_sessions = serializers.IntegerField()
    average_hours_per_employee = serializers.FloatField()
    average_hours_per_day = serializers.FloatField()
    top_performer = UserListSerializer(allow_null=True)
    daily_breakdown = DailySummarySerializer(many=True)

class EmployeeReportSerializer(serializers.Serializer):
    """Serializer for employee-specific reports."""
    
    employee = UserListSerializer()
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    total_minutes = serializers.IntegerField()
    total_hours = serializers.FloatField()
    days_worked = serializers.IntegerField()
    sessions_count = serializers.IntegerField()
    average_daily_hours = serializers.FloatField()
    average_session_hours = serializers.FloatField()
    longest_session_minutes = serializers.IntegerField()
    shortest_session_minutes = serializers.IntegerField()
    total_earnings = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    
class TeamReportSerializer(serializers.Serializer):
    """Serializer for team reports."""
    
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    total_employees = serializers.IntegerField()
    employees_with_timecards = serializers.IntegerField()
    total_minutes = serializers.IntegerField()
    total_hours = serializers.FloatField()
    total_sessions = serializers.IntegerField()
    average_hours_per_employee = serializers.FloatField()
    top_performer = EmployeeReportSerializer(allow_null=True)
    employee_breakdown = EmployeeReportSerializer(many=True)
    
class MonthlyReportSerializer(serializers.Serializer):
    """Serializer for monthly reports."""
    
    month = serializers.IntegerField()
    year = serializers.IntegerField()
    total_minutes = serializers.IntegerField()
    total_hours = serializers.FloatField()
    days_worked = serializers.IntegerField()
    sessions_count = serializers.IntegerField()
    employees_worked = serializers.IntegerField()
    average_daily_hours = serializers.FloatField()
    weekly_breakdown = WeeklyReportSerializer(many=True)

class ReportRequestSerializer(serializers.Serializer):
    """Serializer for report request parameters."""
    
    report_type = serializers.ChoiceField(choices=['daily', 'weekly', 'monthly', 'employee', 'team'])
    start_date = serializers.DateField()
    end_date = serializers.DateField(required=False)
    employee_id = serializers.IntegerField(required=False)
    
    def validate(self, attrs):
        report_type = attrs.get('report_type')
        start_date = attrs.get('start_date')
        end_date = attrs.get('end_date')
        
        if report_type == 'daily':
            # For daily reports, end_date should equal start_date or be None
            if end_date and end_date != start_date:
                raise serializers.ValidationError(
                    "For daily reports, end_date should be the same as start_date or not provided."
                )
        elif report_type == 'weekly':
            # For weekly reports, end_date should be exactly 7 days after start_date
            if end_date:
                expected_end = start_date + timedelta(days=6)
                if end_date != expected_end:
                    raise serializers.ValidationError(
                        "For weekly reports, end_date should be exactly 7 days after start_date."
                    )
        elif report_type == 'employee' or report_type == 'team':
            # For employee/team reports, end_date is required
            if not end_date:
                raise serializers.ValidationError(
                    "For employee and team reports, end_date is required."
                )
        
        if end_date and end_date < start_date:
            raise serializers.ValidationError("end_date must be after or equal to start_date.")
        
        return attrs
