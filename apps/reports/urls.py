from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    # Daily Reports
    path('daily/', views.daily_report_view, name='daily-report'),
    path('daily/summary/', views.daily_summary_view, name='daily-summary'),
    
    # Weekly Reports
    path('weekly/', views.weekly_report_view, name='weekly-report'),
    path('weekly/summary/', views.weekly_summary_view, name='weekly-summary'),
    
    # Employee and Team Reports
    path('employee/', views.employee_report_view, name='employee-report'),
    path('team/', views.team_report_view, name='team-report'),
]
