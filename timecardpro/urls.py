"""
URL configuration for timecardpro project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.reverse import reverse

@api_view(['GET'])
def api_root_view(request):
    """API root endpoint showing all available endpoints."""
    if request.user.is_authenticated:
        data = {
            'message': 'TimeCard Pro API',
            'version': '1.0.0',
            'endpoints': {
                'authentication': {
                    'register': reverse('users:register'),
                    'login': reverse('users:login'),
                    'logout': reverse('users:logout'),
                    'token_refresh': reverse('users:token_refresh'),
                    'profile': reverse('users:profile'),
                },
                'users': {
                    'list': reverse('users:user-list'),
                    'stats': reverse('users:user-stats'),
                },
                'time_cards': {
                    'list': reverse('timecards:timecard-list'),
                    'clock_in': reverse('timecards:clock-in'),
                    'clock_out': reverse('timecards:clock-out'),
                    'my_timecards': reverse('timecards:my-timecards'),
                    'active_timecard': reverse('timecards:active-timecard'),
                    'stats': reverse('timecards:timecard-stats'),
                },
                'reports': {
                    'daily': reverse('reports:daily-report'),
                    'daily_summary': reverse('reports:daily-summary'),
                    'weekly': reverse('reports:weekly-report'),
                    'weekly_summary': reverse('reports:weekly-summary'),
                    'employee': reverse('reports:employee-report'),
                    'team': reverse('reports:team-report'),
                }
            },
            'user': {
                'id': request.user.id,
                'email': request.user.email,
                'role': request.user.role,
                'full_name': request.user.get_full_name(),
            }
        }
    else:
        data = {
            'message': 'TimeCard Pro API',
            'version': '1.0.0',
            'endpoints': {
                'authentication': {
                    'register': reverse('users:register'),
                    'login': reverse('users:login'),
                    'token_refresh': reverse('users:token_refresh'),
                }
            }
        }
    
    return Response(data)

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # API endpoints
    path('api/auth/', include('apps.users.urls')),
    path('api/time-cards/', include('apps.timecards.urls')),
    path('api/reports/', include('apps.reports.urls')),
    
    # API Root
    path('api/', api_root_view),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
