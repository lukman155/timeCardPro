# TimeCard Pro API Documentation

## Overview

TimeCard Pro is a Django REST API backend for employee time tracking and attendance management. It provides role-based access control for employees, managers, and administrators.

## Base URL

```
http://localhost:8000/api/
```

## Authentication

The API uses JWT (JSON Web Token) authentication. Include the token in the Authorization header:

```
Authorization: Bearer <your_jwt_token>
```

### Authentication Endpoints

#### Register User
```
POST /api/auth/register/
```

Request Body:
```json
{
    "email": "user@example.com",
    "username": "username",
    "first_name": "John",
    "last_name": "Doe",
    "password": "securepassword123",
    "password_confirm": "securepassword123"
}
```

Response:
```json
{
    "user": {
        "id": 1,
        "email": "user@example.com",
        "role": "employee",
        "full_name": "John Doe"
    },
    "tokens": {
        "access": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
        "refresh": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
    }
}
```

#### Login
```
POST /api/auth/login/
```

Request Body:
```json
{
    "email": "user@example.com",
    "password": "securepassword123"
}
```

Response:
```json
{
    "user": {
        "id": 1,
        "email": "user@example.com",
        "role": "employee",
        "full_name": "John Doe"
    },
    "tokens": {
        "access": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
        "refresh": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
    }
}
```

#### Refresh Token
```
POST /api/auth/token/refresh/
```

Request Body:
```json
{
    "refresh": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
}
```

#### Logout
```
POST /api/auth/logout/
```

Request Body:
```json
{
    "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
}
```

## User Management

#### Get User Profile
```
GET /api/auth/profile/
```

#### Update User Profile
```
PATCH /api/auth/profile/
```

#### List Users (Admin/Manager Only)
```
GET /api/auth/users/
```

Query Parameters:
- `start_date`: Filter by start date (YYYY-MM-DD)
- `end_date`: Filter by end date (YYYY-MM-DD)
- `role`: Filter by role (admin, manager, employee)
- `search`: Search by email, name, or employee ID

#### User Statistics (Admin/Manager Only)
```
GET /api/auth/stats/
```

## Time Cards

#### Clock In
```
POST /api/time-cards/clock-in/
```

Request Body:
```json
{
    "notes": "Starting morning shift"
}
```

Response:
```json
{
    "message": "Successfully clocked in",
    "timecard": {
        "id": 123,
        "employee": "John Doe",
        "clock_in_at": "2024-01-15T09:00:00Z",
        "is_active": true
    }
}
```

#### Clock Out
```
POST /api/time-cards/clock-out/
```

Request Body:
```json
{
    "notes": "Finishing morning shift"
}
```

#### Get My Time Cards
```
GET /api/time-cards/me/
```

Query Parameters:
- `start_date`: Filter by start date (YYYY-MM-DD)
- `end_date`: Filter by end date (YYYY-MM-DD)
- `is_active`: Filter by active status (true/false)

#### Get Active Time Card
```
GET /api/time-cards/me/active/
```

#### List Time Cards
```
GET /api/time-cards/
```

Query Parameters:
- `start_date`: Filter by start date
- `end_date`: Filter by end date
- `employee_id`: Filter by employee (Admin/Manager only)
- `is_active`: Filter by active status
- `search`: Search by employee details
- `ordering`: Sort by field (e.g., -clock_in_at, date, worked_minutes)

#### Time Card Statistics
```
GET /api/time-cards/stats/
```

Query Parameters:
- `start_date`: Start date for statistics
- `end_date`: End date for statistics
- `employee_id`: Employee ID (Admin/Manager only)

## Reports

#### Daily Report
```
GET /api/reports/daily/
```

Query Parameters:
- `date`: Report date (YYYY-MM-DD, default: today)
- `employee_id`: Employee ID (Admin/Manager only)

#### Daily Summary
```
GET /api/reports/daily/summary/
```

#### Weekly Report
```
GET /api/reports/weekly/
```

Query Parameters:
- `start_date`: Week start date (YYYY-MM-DD, default: current Monday)
- `employee_id`: Employee ID (Admin/Manager only)

#### Weekly Summary
```
GET /api/reports/weekly/summary/
```

#### Employee Report
```
GET /api/reports/employee/
```

Query Parameters:
- `employee_id`: Employee ID (optional, defaults to current user)
- `start_date`: Start date (required)
- `end_date`: End date (required)

#### Team Report
```
GET /api/reports/team/
```

Query Parameters:
- `start_date`: Start date (required)
- `end_date`: End date (required)

## Roles and Permissions

### Employee
- Can clock in/out
- Can view own time cards
- Cannot access reports
- Cannot manage other users

### Manager
- Can view employee time cards
- Can access reports for team members
- Can create and manage employee users
- Cannot clock in/out on behalf of employees

### Admin
- Full access to all features
- Can manage all users
- Can view all reports
- Can create manual time cards

## Error Responses

### 400 Bad Request
```json
{
    "error": "Invalid data provided",
    "details": {
        "field": ["error message"]
    }
}
```

### 401 Unauthorized
```json
{
    "error": "Authentication credentials were not provided",
    "details": "Token is missing or invalid"
}
```

### 403 Forbidden
```json
{
    "error": "Permission denied",
    "details": "You do not have permission to perform this action"
}
```

### 404 Not Found
```json
{
    "error": "Resource not found",
    "details": "The requested resource does not exist"
}
```

### 500 Internal Server Error
```json
{
    "error": "Internal server error",
    "details": "An unexpected error occurred"
}
```

## Rate Limiting

- Requests are limited to 1000 per hour per user
- Rate limit headers are included in responses:
  - `X-RateLimit-Limit`: Total requests allowed per hour
  - `X-RateLimit-Remaining`: Remaining requests in current hour
  - `X-RateLimit-Reset`: Unix timestamp when rate limit resets

## Pagination

List endpoints support pagination with the following parameters:
- `page`: Page number (default: 1)
- `page_size`: Items per page (default: 20, max: 100)

Response format:
```json
{
    "count": 150,
    "next": "http://localhost:8000/api/time-cards/?page=2",
    "previous": null,
    "results": [...]
}
```

## Date Format

All dates use ISO 8601 format: `YYYY-MM-DD` for dates and `YYYY-MM-DDTHH:MM:SSZ` for datetimes.

## Timezone Handling

All timestamps are stored and returned in UTC. Client applications should handle timezone conversion as needed.

## Testing

Use the provided test suite:
```bash
python manage.py test
```

Or with pytest:
```bash
pytest
```

## Development Setup

1. Copy `.env.example` to `.env`
2. Configure your database settings in `.env`
3. Run migrations:
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```
4. Create a superuser:
   ```bash
   python manage.py createsuperuser
   ```
5. Start the development server:
   ```bash
   python manage.py runserver
   ```

## Production Deployment

- Set `DJANGO_ENV=production` environment variable
- Configure PostgreSQL database settings
- Set `SECRET_KEY` to a secure random value
- Configure email settings for notifications
- Set `ALLOWED_HOSTS` to your domain(s)
- Ensure `DEBUG=False` in production
