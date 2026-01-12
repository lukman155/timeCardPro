"""
Django settings for timecardpro project.

This file selects the appropriate settings module based on the DJANGO_ENV environment variable.
"""

import os

# Get the environment (default to development)
DJANGO_ENV = os.environ.get('DJANGO_ENV', 'development')

if DJANGO_ENV == 'production':
    from .settings.production import *
elif DJANGO_ENV == 'development':
    from .settings.development import *
else:
    raise ValueError(f"Unknown DJANGO_ENV: {DJANGO_ENV}")
