from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db.models import Sum, Count, Avg, Min, Max, Q
from django.utils import timezone
from datetime import date, timedelta
from apps.timecards.models import TimeCard
from apps.users.models import User
from apps.users.permissions import CanViewReports
from .models import ReportCache
from .serializers import (
    DailyReportSerializer,
    DailySummarySerializer,
    WeeklyReportSerializer,
    WeeklySummarySerializer,
    EmployeeReportSerializer,
    TeamReportSerializer,
    MonthlyReportSerializer,
    ReportRequestSerializer
)

@api_view(['GET'])
@permission_classes([CanViewReports])
def daily_report_view(request):
    """Generate daily time card reports."""
    report_date = request.query_params.get('date')
    employee_id = request.query_params.get('employee_id')
    
    if not report_date:
        report_date = timezone.now().date()
    else:
        try:
            report_date = date.fromisoformat(report_date)
        except ValueError:
            return Response({'error': 'Invalid date format. Use YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
    
    queryset = TimeCard.objects.filter(date=report_date).select_related('employee')
    
    # Filter by employee if specified
    if employee_id:
        if not (request.user.is_admin or request.user.is_manager):
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
        queryset = queryset.filter(employee_id=employee_id)
    elif request.user.is_employee:
        # Employees can only see their own reports
        queryset = queryset.filter(employee=request.user)
    elif request.user.is_manager:
        # Managers can see employee reports
        queryset = queryset.filter(employee__role='employee')
    
    # Order by clock-in time
    queryset = queryset.order_by('clock_in_at')
    
    # Serialize individual time cards
    report_data = []
    for timecard in queryset:
        report_data.append({
            'date': timecard.date,
            'employee_id': timecard.employee.id,
            'employee_name': timecard.employee.get_full_name(),
            'employee_email': timecard.employee.email,
            'clock_in_time': timecard.clock_in_at,
            'clock_out_time': timecard.clock_out_at,
            'worked_minutes': timecard.worked_minutes,
            'worked_hours': timecard.worked_hours,
            'notes': timecard.notes or '',
            'is_active': timecard.is_active
        })
    
    return Response(report_data)

@api_view(['GET'])
@permission_classes([CanViewReports])
def daily_summary_view(request):
    """Generate daily summary report."""
    report_date = request.query_params.get('date')
    
    if not report_date:
        report_date = timezone.now().date()
    else:
        try:
            report_date = date.fromisoformat(report_date)
        except ValueError:
            return Response({'error': 'Invalid date format. Use YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
    
    queryset = TimeCard.objects.filter(date=report_date).select_related('employee')
    
    # Apply role-based filtering
    if request.user.is_employee:
        queryset = queryset.filter(employee=request.user)
    elif request.user.is_manager:
        queryset = queryset.filter(employee__role='employee')
    
    # Calculate summary statistics
    completed_cards = queryset.filter(clock_out_at__isnull=False)
    active_cards = queryset.filter(clock_out_at__isnull=True)
    
    summary = {
        'date': report_date,
        'total_minutes': completed_cards.aggregate(total=Sum('worked_minutes'))['total'] or 0,
        'total_hours': round((completed_cards.aggregate(total=Sum('worked_minutes'))['total'] or 0) / 60, 2),
        'sessions_count': queryset.count(),
        'first_clock_in': queryset.aggregate(first=Min('clock_in_at'))['first'],
        'last_clock_out': completed_cards.aggregate(last=Max('clock_out_at'))['last'],
        'active_sessions': active_cards.count(),
        'employees_worked': completed_cards.values('employee').distinct().count()
    }
    
    serializer = DailySummarySerializer(summary)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([CanViewReports])
def weekly_report_view(request):
    """Generate weekly time card reports."""
    start_date = request.query_params.get('start_date')
    employee_id = request.query_params.get('employee_id')
    
    if not start_date:
        # Default to current week (Monday to Sunday)
        today = timezone.now().date()
        start_date = today - timedelta(days=today.weekday())
    else:
        try:
            start_date = date.fromisoformat(start_date)
        except ValueError:
            return Response({'error': 'Invalid date format. Use YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
    
    end_date = start_date + timedelta(days=6)
    
    queryset = TimeCard.objects.filter(
        date__gte=start_date,
        date__lte=end_date
    ).select_related('employee')
    
    # Apply role-based filtering
    if employee_id:
        if not (request.user.is_admin or request.user.is_manager):
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
        queryset = queryset.filter(employee_id=employee_id)
    elif request.user.is_employee:
        queryset = queryset.filter(employee=request.user)
    elif request.user.is_manager:
        queryset = queryset.filter(employee__role='employee')
    
    # Group by employee
    employees_data = {}
    for timecard in queryset:
        emp_id = timecard.employee.id
        if emp_id not in employees_data:
            employees_data[emp_id] = {
                'week_start': start_date,
                'week_end': end_date,
                'employee_id': emp_id,
                'employee_name': timecard.employee.get_full_name(),
                'employee_email': timecard.employee.email,
                'total_minutes': 0,
                'sessions_count': 0,
                'days_worked': set()
            }
        
        employees_data[emp_id]['total_minutes'] += timecard.worked_minutes
        employees_data[emp_id]['sessions_count'] += 1
        if timecard.clock_out_at:  # Only count days with completed sessions
            employees_data[emp_id]['days_worked'].add(timecard.date)
    
    # Calculate derived fields
    report_data = []
    for emp_data in employees_data.values():
        emp_data['days_worked'] = len(emp_data['days_worked'])
        emp_data['total_hours'] = round(emp_data['total_minutes'] / 60, 2)
        emp_data['average_daily_hours'] = round(emp_data['total_hours'] / max(emp_data['days_worked'], 1), 2)
        emp_data['average_session_hours'] = round(emp_data['total_hours'] / max(emp_data['sessions_count'], 1), 2)
        report_data.append(emp_data)
    
    # Sort by total hours (descending)
    report_data.sort(key=lambda x: x['total_hours'], reverse=True)
    
    serializer = WeeklyReportSerializer(report_data, many=True)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([CanViewReports])
def weekly_summary_view(request):
    """Generate weekly summary report."""
    start_date = request.query_params.get('start_date')
    
    if not start_date:
        # Default to current week
        today = timezone.now().date()
        start_date = today - timedelta(days=today.weekday())
    else:
        try:
            start_date = date.fromisoformat(start_date)
        except ValueError:
            return Response({'error': 'Invalid date format. Use YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
    
    end_date = start_date + timedelta(days=6)
    
    queryset = TimeCard.objects.filter(
        date__gte=start_date,
        date__lte=end_date
    ).select_related('employee')
    
    # Apply role-based filtering
    if request.user.is_employee:
        queryset = queryset.filter(employee=request.user)
    elif request.user.is_manager:
        queryset = queryset.filter(employee__role='employee')
    
    completed_cards = queryset.filter(clock_out_at__isnull=False)
    
    # Calculate summary
    total_minutes = completed_cards.aggregate(total=Sum('worked_minutes'))['total'] or 0
    employees_worked = completed_cards.values('employee').distinct().count()
    
    # Find top performer
    employee_stats = {}
    for timecard in completed_cards:
        emp_id = timecard.employee.id
        if emp_id not in employee_stats:
            employee_stats[emp_id] = {'employee': timecard.employee, 'minutes': 0}
        employee_stats[emp_id]['minutes'] += timecard.worked_minutes
    
    top_performer = None
    if employee_stats:
        top_emp = max(employee_stats.values(), key=lambda x: x['minutes'])
        from apps.users.serializers import UserListSerializer
        top_performer = UserListSerializer(top_emp['employee']).data
    
    summary = {
        'week_start': start_date,
        'week_end': end_date,
        'total_minutes': total_minutes,
        'total_hours': round(total_minutes / 60, 2),
        'days_in_week': 7,
        'employees_worked': employees_worked,
        'total_sessions': completed_cards.count(),
        'average_hours_per_employee': round((total_minutes / 60) / max(employees_worked, 1), 2),
        'average_hours_per_day': round((total_minutes / 60) / 7, 2),
        'top_performer': top_performer
    }
    
    serializer = WeeklySummarySerializer(summary)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([CanViewReports])
def employee_report_view(request):
    """Generate employee-specific report for a date range."""
    employee_id = request.query_params.get('employee_id')
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    if not all([start_date, end_date]):
        return Response({
            'error': 'start_date and end_date are required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        start_date = date.fromisoformat(start_date)
        end_date = date.fromisoformat(end_date)
    except ValueError:
        return Response({'error': 'Invalid date format. Use YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
    
    # Determine which employee to report on
    if employee_id:
        if not (request.user.is_admin or request.user.is_manager):
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
        try:
            employee = User.objects.get(id=employee_id)
        except User.DoesNotExist:
            return Response({'error': 'Employee not found'}, status=status.HTTP_404_NOT_FOUND)
    else:
        employee = request.user
    
    # Get time cards for the period
    queryset = TimeCard.objects.filter(
        employee=employee,
        date__gte=start_date,
        date__lte=end_date
    ).order_by('clock_in_at')
    
    completed_cards = queryset.filter(clock_out_at__isnull=False)
    
    # Calculate statistics
    total_minutes = completed_cards.aggregate(total=Sum('worked_minutes'))['total'] or 0
    days_worked = completed_cards.values('date').distinct().count()
    sessions_count = completed_cards.count()
    
    longest_session = completed_cards.aggregate(longest=Max('worked_minutes'))['longest'] or 0
    shortest_session = completed_cards.aggregate(shortest=Min('worked_minutes'))['shortest'] or 0
    
    from apps.users.serializers import UserListSerializer
    
    report = {
        'employee': UserListSerializer(employee).data,
        'period_start': start_date,
        'period_end': end_date,
        'total_minutes': total_minutes,
        'total_hours': round(total_minutes / 60, 2),
        'days_worked': days_worked,
        'sessions_count': sessions_count,
        'average_daily_hours': round((total_minutes / 60) / max(days_worked, 1), 2),
        'average_session_hours': round((total_minutes / 60) / max(sessions_count, 1), 2),
        'longest_session_minutes': longest_session,
        'shortest_session_minutes': shortest_session,
        'total_earnings': None  # Placeholder for future payroll integration
    }
    
    serializer = EmployeeReportSerializer(report)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([CanViewReports])
def team_report_view(request):
    """Generate team report for a date range (managers and admins only)."""
    if not (request.user.is_admin or request.user.is_manager):
        return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
    
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    if not all([start_date, end_date]):
        return Response({
            'error': 'start_date and end_date are required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        start_date = date.fromisoformat(start_date)
        end_date = date.fromisoformat(end_date)
    except ValueError:
        return Response({'error': 'Invalid date format. Use YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
    
    # Get employees to include in report
    if request.user.is_admin:
        employees = User.objects.filter(role='employee')
    else:  # Manager
        employees = User.objects.filter(role='employee')
    
    # Generate report for each employee
    employee_reports = []
    top_performer = None
    max_hours = 0
    
    for employee in employees:
        queryset = TimeCard.objects.filter(
            employee=employee,
            date__gte=start_date,
            date__lte=end_date,
            clock_out_at__isnull=False
        )
        
        total_minutes = queryset.aggregate(total=Sum('worked_minutes'))['total'] or 0
        days_worked = queryset.values('date').distinct().count()
        sessions_count = queryset.count()
        
        total_hours = total_minutes / 60
        
        employee_report = {
            'employee': {
                'id': employee.id,
                'email': employee.email,
                'full_name': employee.get_full_name(),
                'role': employee.role
            },
            'period_start': start_date,
            'period_end': end_date,
            'total_minutes': total_minutes,
            'total_hours': round(total_hours, 2),
            'days_worked': days_worked,
            'sessions_count': sessions_count,
            'average_daily_hours': round(total_hours / max(days_worked, 1), 2),
            'average_session_hours': round(total_hours / max(sessions_count, 1), 2),
            'longest_session_minutes': queryset.aggregate(longest=Max('worked_minutes'))['longest'] or 0,
            'shortest_session_minutes': queryset.aggregate(shortest=Min('worked_minutes'))['shortest'] or 0,
            'total_earnings': None
        }
        
        employee_reports.append(employee_report)
        
        # Track top performer
        if total_hours > max_hours:
            max_hours = total_hours
            top_performer = employee_report
    
    # Sort by total hours (descending)
    employee_reports.sort(key=lambda x: x['total_hours'], reverse=True)
    
    # Calculate team totals
    team_total_minutes = sum(emp['total_minutes'] for emp in employee_reports)
    
    team_report = {
        'period_start': start_date,
        'period_end': end_date,
        'total_employees': employees.count(),
        'employees_with_timecards': len([emp for emp in employee_reports if emp['sessions_count'] > 0]),
        'total_minutes': team_total_minutes,
        'total_hours': round(team_total_minutes / 60, 2),
        'total_sessions': sum(emp['sessions_count'] for emp in employee_reports),
        'average_hours_per_employee': round((team_total_minutes / 60) / max(employees.count(), 1), 2),
        'top_performer': top_performer,
        'employee_breakdown': employee_reports
    }
    
    serializer = TeamReportSerializer(team_report)
    return Response(serializer.data)
