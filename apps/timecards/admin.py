from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from .models import TimeCard

@admin.register(TimeCard)
class TimeCardAdmin(admin.ModelAdmin):
    """Admin configuration for TimeCard model."""
    
    list_display = (
        'employee_email', 'clock_in_at', 'clock_out_at', 
        'duration_display', 'worked_minutes', 'is_active_status'
    )
    list_filter = (
        'date', 'employee__role', 'employee__department', 
        'created_at', 'is_active'
    )
    search_fields = (
        'employee__email', 'employee__first_name', 'employee__last_name',
        'employee__employee_id', 'notes'
    )
    readonly_fields = ('worked_minutes', 'date', 'created_at', 'updated_at')
    date_hierarchy = 'clock_in_at'
    
    fieldsets = (
        ('Time Card Information', {
            'fields': (
                'employee', 'clock_in_at', 'clock_out_at', 
                'worked_minutes', 'date'
            )
        }),
        ('Additional Information', {
            'fields': ('notes',),
            'classes': ('collapse',)
        }),
        ('System Information', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def employee_email(self, obj):
        """Display employee email with link to user admin."""
        url = reverse('admin:users_user_change', args=[obj.employee.pk])
        return format_html('<a href="{}">{}</a>', url, obj.employee.email)
    employee_email.short_description = 'Employee'
    employee_email.admin_order_field = 'employee__email'
    
    def is_active_status(self, obj):
        """Display active status with color coding."""
        if obj.is_active:
            return format_html(
                '<span style="color: green; font-weight: bold;">Active</span>'
            )
        else:
            return format_html(
                '<span style="color: blue;">Completed</span>'
            )
    is_active_status.short_description = 'Status'
    is_active_status.admin_order_field = 'clock_out_at'
    
    def get_queryset(self, request):
        """Optimize queries and filter based on user role."""
        queryset = super().get_queryset(request).select_related('employee')
        
        # If user is a manager, only show timecards for employees they can manage
        if request.user.is_manager:
            return queryset.filter(employee__role='employee')
        
        return queryset
    
    def get_readonly_fields(self, request, obj=None):
        """Make some fields readonly based on user role."""
        readonly_fields = list(self.readonly_fields)
        
        # Non-admin users cannot edit clock times
        if not request.user.is_admin:
            readonly_fields.extend(['clock_in_at', 'clock_out_at'])
        
        return readonly_fields
    
    def has_delete_permission(self, request, obj=None):
        """Only admins can delete time cards."""
        return request.user.is_admin
    
    def has_add_permission(self, request):
        """Only admins can manually add time cards."""
        return request.user.is_admin
    
    def has_change_permission(self, request, obj=None):
        """Admins can change any time card, managers can only add notes."""
        if request.user.is_admin:
            return True
        elif request.user.is_manager and obj:
            # Managers can only edit notes
            return True
        return False
