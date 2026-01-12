from django.urls import path
from . import views

app_name = 'timecards'

urlpatterns = [
    # Time Card CRUD
    path('', views.TimeCardListView.as_view(), name='timecard-list'),
    path('<int:pk>/', views.TimeCardDetailView.as_view(), name='timecard-detail'),
    
    # Clock In/Out
    path('clock-in/', views.clock_in_view, name='clock-in'),
    path('clock-out/', views.clock_out_view, name='clock-out'),
    
    # User-specific endpoints
    path('me/', views.my_timecards_view, name='my-timecards'),
    path('me/active/', views.active_timecard_view, name='active-timecard'),
    
    # Statistics
    path('stats/', views.timecard_stats_view, name='timecard-stats'),
]
