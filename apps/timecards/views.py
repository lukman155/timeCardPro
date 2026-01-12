from rest_framework import status, generics, permissions, filters
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.utils import timezone
from django.db.models import Q, Sum, Count, Avg
from django.http import Http404
from datetime import date, timedelta
from .models import TimeCard
from .serializers import (
    TimeCardSerializer,
    TimeCardListSerializer,
    TimeCardCreateSerializer,
    TimeCardUpdateSerializer,
    ClockInSerializer,
    ClockOutSerializer,
    TimeCardSummarySerializer,
    WeeklySummarySerializer,
    EmployeeSummarySerializer
)
from apps.users.permissions import IsAdminUser, IsManagerOrAdmin, IsOwnerOrReadOnly, CanManageUser, IsEmployee

class TimeCardListView(generics.ListCreateAPIView):
    """List and create time cards."""
    
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['employee__email', 'employee__first_name', 'employee__last_name', 'notes']
    ordering_fields = ['clock_in_at', 'date', 'worked_minutes']
    ordering = ['-clock_in_at']
    
    def get_queryset(self):
        user = self.request.user
        queryset = TimeCard.objects.select_related('employee')
        
        if user.is_admin:
            # Admins can see all time cards
            pass
        elif user.is_manager:
            # Managers can see time cards of employees
            queryset = queryset.filter(employee__role='employee')
        else:
            # Employees can only see their own time cards
            queryset = queryset.filter(employee=user)
        
        # Filter by date range if provided
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        
        if start_date:
            queryset = queryset.filter(date__gte=start_date)
        if end_date:
            queryset = queryset.filter(date__lte=end_date)
        
        # Filter by employee if provided (admin/manager only)
        employee_id = self.request.query_params.get('employee_id')
        if employee_id and (user.is_admin or user.is_manager):
            queryset = queryset.filter(employee_id=employee_id)
        
        # Filter by active status
        is_active = self.request.query_params.get('is_active')
        if is_active is not None:
            if is_active.lower() == 'true':
                queryset = queryset.filter(clock_out_at__isnull=True)
            elif is_active.lower() == 'false':
                queryset = queryset.filter(clock_out_at__isnull=False)
        
        return queryset
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            # Only admins can create time cards manually
            if self.request.user.is_admin:
                return TimeCardCreateSerializer
            else:
                self.permission_denied(self.request)
        return TimeCardListSerializer
    
    def perform_create(self, serializer):
        # Only admins can create time cards
        if not self.request.user.is_admin:
            self.permission_denied(self.request)
        serializer.save()

class TimeCardDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a specific time card."""
    
    serializer_class = TimeCardSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrReadOnly]
    
    def get_queryset(self):
        user = self.request.user
        
        if user.is_admin:
            return TimeCard.objects.all()
        elif user.is_manager:
            return TimeCard.objects.filter(employee__role='employee')
        else:
            return TimeCard.objects.filter(employee=user)
    
    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            # Only admins can update time cards
            if self.request.user.is_admin:
                return TimeCardUpdateSerializer
            else:
                return TimeCardSerializer
        return TimeCardSerializer
    
    def perform_update(self, serializer):
        # Only admins can update time cards
        if not self.request.user.is_admin:
            self.permission_denied(self.request)
        serializer.save()
    
    def perform_destroy(self, instance):
        # Only admins can delete time cards
        if not self.request.user.is_admin:
            self.permission_denied(self.request)
        instance.delete()

@api_view(['POST'])
@permission_classes([IsEmployee])
def clock_in_view(request):
    """Clock in endpoint for employees."""
    serializer = ClockInSerializer(data=request.data, context={'request': request})
    serializer.is_valid(raise_exception=True)
    
    timecard = serializer.save()
    
    return Response({
        'message': 'Successfully clocked in',
        'timecard': TimeCardSerializer(timecard).data
    }, status=status.HTTP_201_CREATED)

@api_view(['POST'])
@permission_classes([IsEmployee])
def clock_out_view(request):
    """Clock out endpoint for employees."""
    serializer = ClockOutSerializer(data=request.data, context={'request': request})
    serializer.is_valid(raise_exception=True)
    
    timecard = serializer.save()
    
    return Response({
        'message': 'Successfully clocked out',
        'timecard': TimeCardSerializer(timecard).data
    }, status=status.HTTP_200_OK)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def my_timecards_view(request):
    """Get current user's time cards."""
    timecards = TimeCard.objects.filter(employee=request.user).order_by('-clock_in_at')
    
    # Apply date filters
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    if start_date:
        timecards = timecards.filter(date__gte=start_date)
    if end_date:
        timecards = timecards.filter(date__lte=end_date)
    
    serializer = TimeCardListSerializer(timecards, many=True)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def active_timecard_view(request):
    """Get current user's active time card."""
    active_timecard = TimeCard.get_active_timecard(request.user)
    
    if not active_timecard:
        return Response({'message': 'No active time card'}, status=status.HTTP_404_NOT_FOUND)
    
    serializer = TimeCardSerializer(active_timecard)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def timecard_stats_view(request):
    """Get time card statistics."""
    user = request.user
    stats = {}
    
    if user.is_employee:
        # Employee stats - only their own
        stats = get_employee_stats(user, request.query_params)
    elif user.is_manager:
        # Manager stats - employees they manage
        employee_id = request.query_params.get('employee_id')
        if employee_id:
            try:
                employee = User.objects.get(id=employee_id, role='employee')
                stats = get_employee_stats(employee, request.query_params)
            except User.DoesNotExist:
                return Response({'error': 'Employee not found'}, status=status.HTTP_404_NOT_FOUND)
        else:
            stats = get_team_stats(user, request.query_params)
    elif user.is_admin:
        # Admin stats - all employees or specific employee
        employee_id = request.query_params.get('employee_id')
        if employee_id:
            try:
                employee = User.objects.get(id=employee_id)
                stats = get_employee_stats(employee, request.query_params)
            except User.DoesNotExist:
                return Response({'error': 'Employee not found'}, status=status.HTTP_404_NOT_FOUND)
        else:
            stats = get_company_stats(request.query_params)
    
    return Response(stats)

def get_employee_stats(employee, params):
    """Get statistics for a specific employee."""
    start_date = params.get('start_date')
    end_date = params.get('end_date')
    
    queryset = TimeCard.objects.filter(employee=employee)
    
    if start_date:
        queryset = queryset.filter(date__gte=start_date)
    if end_date:
        queryset = queryset.filter(date__lte=end_date)
    
    completed_cards = queryset.filter(clock_out_at__isnull=False)
    active_cards = queryset.filter(clock_out_at__isnull=True)
    
    total_minutes = completed_cards.aggregate(total=Sum('worked_minutes'))['total'] or 0
    total_hours = round(total_minutes / 60, 2)
    
    return {
        'total_sessions': queryset.count(),
        'completed_sessions': completed_cards.count(),
        'active_sessions': active_cards.count(),
        'total_minutes': total_minutes,
        'total_hours': total_hours,
        'average_session_hours': round(total_hours / max(completed_cards.count(), 1), 2)
    }

def get_team_stats(manager, params):
    """Get statistics for employees managed by a manager."""
    employees = User.objects.filter(role='employee')
    queryset = TimeCard.objects.filter(employee__in=employees)
    
    start_date = params.get('start_date')
    end_date = params.get('end_date')
    
    if start_date:
        queryset = queryset.filter(date__gte=start_date)
    if end_date:
        queryset = queryset.filter(date__lte=end_date)
    
    completed_cards = queryset.filter(clock_out_at__isnull=False)
    active_cards = queryset.filter(clock_out_at__isnull=True)
    
    total_minutes = completed_cards.aggregate(total=Sum('worked_minutes'))['total'] or 0
    total_hours = round(total_minutes / 60, 2)
    
    return {
        'total_employees': employees.count(),
        'total_sessions': queryset.count(),
        'completed_sessions': completed_cards.count(),
        'active_sessions': active_cards.count(),
        'total_minutes': total_minutes,
        'total_hours': total_hours,
        'average_hours_per_employee': round(total_hours / max(employees.count(), 1), 2)
    }

def get_company_stats(params):
    """Get company-wide statistics."""
    queryset = TimeCard.objects.all()
    
    start_date = params.get('start_date')
    end_date = params.get('end_date')
    
    if start_date:
        queryset = queryset.filter(date__gte=start_date)
    if end_date:
        queryset = queryset.filter(date__lte=end_date)
    
    completed_cards = queryset.filter(clock_out_at__isnull=False)
    active_cards = queryset.filter(clock_out_at__isnull=True)
    
    total_minutes = completed_cards.aggregate(total=Sum('worked_minutes'))['total'] or 0
    total_hours = round(total_minutes / 60, 2)
    
    # Employee counts by role
    from apps.users.models import User
    employees = User.objects.filter(role='employee')
    managers = User.objects.filter(role='manager')
    admins = User.objects.filter(role='admin')
    
    return {
        'total_employees': employees.count(),
        'total_managers': managers.count(),
        'total_admins': admins.count(),
        'total_sessions': queryset.count(),
        'completed_sessions': completed_cards.count(),
        'active_sessions': active_cards.count(),
        'total_minutes': total_minutes,
        'total_hours': total_hours,
        'average_hours_per_employee': round(total_hours / max(employees.count(), 1), 2)
    }

# Import User for the stats functions
from apps.users.models import User
