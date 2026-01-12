from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from datetime import timedelta

User = get_user_model()

class TimeCard(models.Model):
    """
    TimeCard model for tracking employee clock-in/clock-out events.
    """
    
    employee = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='timecards',
        limit_choices_to={'role': User.Role.EMPLOYEE}
    )
    clock_in_at = models.DateTimeField(
        help_text='Time when employee clocked in',
        db_index=True
    )
    clock_out_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Time when employee clocked out',
        db_index=True
    )
    worked_minutes = models.PositiveIntegerField(
        default=0,
        help_text='Total worked minutes in this session'
    )
    date = models.DateField(
        help_text='Date of the time card (auto-calculated from clock_in)',
        db_index=True
    )
    notes = models.TextField(
        blank=True,
        null=True,
        help_text='Optional notes for this time card'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'timecards'
        verbose_name = 'Time Card'
        verbose_name_plural = 'Time Cards'
        ordering = ['-clock_in_at']
        indexes = [
            models.Index(fields=['employee', 'date']),
            models.Index(fields=['employee', 'clock_in_at']),
        ]
    
    def __str__(self):
        status = "Active" if self.is_active else f"Completed ({self.worked_minutes} min)"
        return f"{self.employee.email} - {self.clock_in_at.strftime('%Y-%m-%d %H:%M')} - {status}"
    
    @property
    def is_active(self):
        """Check if this time card is currently active (clocked in but not clocked out)."""
        return self.clock_out_at is None
    
    @property
    def worked_hours(self):
        """Return worked hours as a float."""
        return round(self.worked_minutes / 60, 2)
    
    @property
    def duration_display(self):
        """Return a human-readable duration."""
        if not self.worked_minutes:
            return "0 minutes"
        
        hours = self.worked_minutes // 60
        minutes = self.worked_minutes % 60
        
        if hours == 0:
            return f"{minutes} minutes"
        elif minutes == 0:
            return f"{hours} hour{'s' if hours != 1 else ''}"
        else:
            return f"{hours} hour{'s' if hours != 1 else ''} {minutes} minutes"
    
    def clean(self):
        """Validate time card data."""
        super().clean()
        
        # Validation rules
        if self.clock_out_at and self.clock_in_at:
            if self.clock_out_at <= self.clock_in_at:
                raise ValidationError('Clock out time must be after clock in time.')
            
            # Check if duration exceeds 24 hours
            duration = self.clock_out_at - self.clock_in_at
            if duration > timedelta(hours=24):
                raise ValidationError('Time card duration cannot exceed 24 hours.')
        
        # Check for overlapping time cards
        overlapping = self.get_overlapping_timecards()
        if overlapping.exists():
            raise ValidationError(
                'Time card overlaps with existing time card. '
                'Employee cannot have multiple active sessions.'
            )
    
    def get_overlapping_timecards(self):
        """Get time cards that overlap with this time card."""
        queryset = TimeCard.objects.filter(employee=self.employee)
        
        if self.pk:
            queryset = queryset.exclude(pk=self.pk)
        
        if self.clock_in_at and self.clock_out_at:
            # Check for any overlap in the range
            return queryset.filter(
                models.Q(
                    clock_in_at__lte=self.clock_in_at,
                    clock_out_at__gte=self.clock_in_at
                ) | models.Q(
                    clock_in_at__lte=self.clock_out_at,
                    clock_out_at__gte=self.clock_out_at
                ) | models.Q(
                    clock_in_at__gte=self.clock_in_at,
                    clock_out_at__lte=self.clock_out_at
                )
            )
        elif self.clock_in_at:
            # Check for active sessions that overlap with clock-in time
            return queryset.filter(
                clock_in_at__lte=self.clock_in_at,
                clock_out_at__isnull=True
            )
        
        return TimeCard.objects.none()
    
    def save(self, *args, **kwargs):
        """Override save to calculate worked minutes and date."""
        # Set date from clock_in_at
        if self.clock_in_at:
            self.date = self.clock_in_at.date()
        
        # Calculate worked minutes if both times are set
        if self.clock_in_at and self.clock_out_at:
            duration = self.clock_out_at - self.clock_in_at
            self.worked_minutes = int(duration.total_seconds() // 60)
        else:
            self.worked_minutes = 0
        
        # Run validation
        self.clean()
        
        super().save(*args, **kwargs)
    
    @classmethod
    def get_active_timecard(cls, employee):
        """Get the active time card for an employee, if any."""
        return cls.objects.filter(
            employee=employee,
            clock_out_at__isnull=True
        ).first()
    
    @classmethod
    def can_clock_in(cls, employee):
        """Check if employee can clock in."""
        active_timecard = cls.get_active_timecard(employee)
        return active_timecard is None
    
    @classmethod
    def can_clock_out(cls, employee):
        """Check if employee can clock out."""
        active_timecard = cls.get_active_timecard(employee)
        return active_timecard is not None
    
    @classmethod
    def clock_in_employee(cls, employee, notes=None):
        """Clock in an employee."""
        if not cls.can_clock_in(employee):
            raise ValidationError('Employee already has an active time card.')
        
        return cls.objects.create(
            employee=employee,
            clock_in_at=timezone.now(),
            notes=notes
        )
    
    def clock_out(self):
        """Clock out this time card."""
        if not self.is_active:
            raise ValidationError('Time card is already closed.')
        
        self.clock_out_at = timezone.now()
        self.save()
    
    @classmethod
    def get_daily_total(cls, employee, date):
        """Get total worked minutes for an employee on a specific date."""
        timecards = cls.objects.filter(
            employee=employee,
            date=date,
            clock_out_at__isnull=False
        )
        return timecards.aggregate(
            total_minutes=models.Sum('worked_minutes')
        )['total_minutes'] or 0
    
    @classmethod
    def get_weekly_total(cls, employee, start_date):
        """Get total worked minutes for an employee in a week."""
        end_date = start_date + timedelta(days=6)
        timecards = cls.objects.filter(
            employee=employee,
            date__gte=start_date,
            date__lte=end_date,
            clock_out_at__isnull=False
        )
        return timecards.aggregate(
            total_minutes=models.Sum('worked_minutes')
        )['total_minutes'] or 0
