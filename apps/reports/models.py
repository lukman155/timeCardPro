from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

class ReportCache(models.Model):
    """
    Cache model for pre-computed reports to improve performance.
    """
    
    REPORT_TYPES = [
        ('daily', 'Daily Report'),
        ('weekly', 'Weekly Report'),
        ('monthly', 'Monthly Report'),
        ('employee_summary', 'Employee Summary'),
        ('team_summary', 'Team Summary'),
    ]
    
    report_type = models.CharField(max_length=20, choices=REPORT_TYPES)
    employee = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='cached_reports'
    )
    date_from = models.DateField()
    date_to = models.DateField()
    data = models.JSONField(help_text='Cached report data')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'report_cache'
        unique_together = ['report_type', 'employee', 'date_from', 'date_to']
        indexes = [
            models.Index(fields=['report_type', 'date_from', 'date_to']),
            models.Index(fields=['employee', 'report_type']),
        ]
    
    def __str__(self):
        employee_str = f" - {self.employee.email}" if self.employee else ""
        return f"{self.get_report_type_display()}{employee_str} ({self.date_from} to {self.date_to})"
