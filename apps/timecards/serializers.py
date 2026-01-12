from rest_framework import serializers
from django.utils import timezone
from django.core.exceptions import ValidationError
from .models import TimeCard
from apps.users.serializers import UserListSerializer

class TimeCardSerializer(serializers.ModelSerializer):
    """Base TimeCard serializer."""
    
    employee_name = serializers.CharField(source='employee.get_full_name', read_only=True)
    employee_email = serializers.EmailField(source='employee.email', read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    worked_hours = serializers.FloatField(read_only=True)
    duration_display = serializers.CharField(read_only=True)
    
    class Meta:
        model = TimeCard
        fields = [
            'id', 'employee', 'employee_name', 'employee_email',
            'clock_in_at', 'clock_out_at', 'worked_minutes', 
            'worked_hours', 'duration_display', 'date', 
            'notes', 'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'date', 'worked_minutes', 'created_at', 'updated_at']

class TimeCardCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating time cards (admin only)."""
    
    employee_name = serializers.CharField(source='employee.get_full_name', read_only=True)
    
    class Meta:
        model = TimeCard
        fields = [
            'id', 'employee', 'employee_name', 'clock_in_at', 
            'clock_out_at', 'notes'
        ]
        read_only_fields = ['id']
    
    def validate(self, attrs):
        # Validate that clock_out is after clock_in
        if attrs.get('clock_out_at') and attrs.get('clock_in_at'):
            if attrs['clock_out_at'] <= attrs['clock_in_at']:
                raise serializers.ValidationError(
                    'Clock out time must be after clock in time.'
                )
        return attrs

class TimeCardListSerializer(serializers.ModelSerializer):
    """Serializer for time card list views."""
    
    employee_name = serializers.CharField(source='employee.get_full_name', read_only=True)
    employee_email = serializers.EmailField(source='employee.email', read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    worked_hours = serializers.FloatField(read_only=True)
    duration_display = serializers.CharField(read_only=True)
    
    class Meta:
        model = TimeCard
        fields = [
            'id', 'employee_name', 'employee_email', 'clock_in_at',
            'clock_out_at', 'worked_minutes', 'worked_hours',
            'duration_display', 'date', 'is_active'
        ]

class ClockInSerializer(serializers.Serializer):
    """Serializer for clocking in."""
    
    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=500,
        help_text='Optional notes for this clock-in session'
    )
    
    def validate(self, attrs):
        user = self.context['request'].user
        
        # Check if user has an active time card
        if TimeCard.get_active_timecard(user):
            raise serializers.ValidationError(
                'You already have an active time card. Please clock out first.'
            )
        
        return attrs
    
    def create(self, validated_data):
        user = self.context['request'].user
        notes = validated_data.get('notes', '')
        
        try:
            timecard = TimeCard.clock_in_employee(user, notes=notes)
            return timecard
        except ValidationError as e:
            raise serializers.ValidationError(str(e))

class ClockOutSerializer(serializers.Serializer):
    """Serializer for clocking out."""
    
    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=500,
        help_text='Optional notes for this clock-out session'
    )
    
    def validate(self, attrs):
        user = self.context['request'].user
        
        # Check if user has an active time card
        active_timecard = TimeCard.get_active_timecard(user)
        if not active_timecard:
            raise serializers.ValidationError(
                'You do not have an active time card. Please clock in first.'
            )
        
        return attrs
    
    def create(self, validated_data):
        user = self.context['request'].user
        notes = validated_data.get('notes', '')
        
        try:
            active_timecard = TimeCard.get_active_timecard(user)
            if notes:
                active_timecard.notes = notes
                active_timecard.save(update_fields=['notes'])
            active_timecard.clock_out()
            return active_timecard
        except ValidationError as e:
            raise serializers.ValidationError(str(e))

class TimeCardUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating time cards (admin only)."""
    
    class Meta:
        model = TimeCard
        fields = ['clock_in_at', 'clock_out_at', 'notes']
    
    def validate(self, attrs):
        # Validate that clock_out is after clock_in
        clock_in = attrs.get('clock_in_at', self.instance.clock_in_at)
        clock_out = attrs.get('clock_out_at', self.instance.clock_out_at)
        
        if clock_out and clock_in:
            if clock_out <= clock_in:
                raise serializers.ValidationError(
                    'Clock out time must be after clock in time.'
                )
        
        return attrs

class TimeCardSummarySerializer(serializers.Serializer):
    """Serializer for time card summaries."""
    
    date = serializers.DateField()
    total_minutes = serializers.IntegerField()
    total_hours = serializers.FloatField()
    sessions_count = serializers.IntegerField()
    first_clock_in = serializers.DateTimeField()
    last_clock_out = serializers.DateTimeField(allow_null=True)

class WeeklySummarySerializer(serializers.Serializer):
    """Serializer for weekly summaries."""
    
    week_start = serializers.DateField()
    week_end = serializers.DateField()
    total_minutes = serializers.IntegerField()
    total_hours = serializers.FloatField()
    days_worked = serializers.IntegerField()
    daily_averages = TimeCardSummarySerializer(many=True)

class EmployeeSummarySerializer(serializers.Serializer):
    """Serializer for employee summaries in reports."""
    
    employee = UserListSerializer(read_only=True)
    total_minutes = serializers.IntegerField()
    total_hours = serializers.FloatField()
    days_worked = serializers.IntegerField()
    average_daily_hours = serializers.FloatField()
    timecards_count = serializers.IntegerField()
