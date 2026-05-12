from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from datetime import date


class UserProfile(models.Model):

    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('staff', 'Staff'),
        ('analyst', 'Analyst'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile', null=True, blank=True
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='staff', null=True, blank=True
    )

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


class Barangay(models.Model):

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    ]

    barangay_name = models.CharField(max_length=100, null=True, blank=True)

    population = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)]
    )

    area_size = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0.01)]
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='active', null=True, blank=True
    )

    class Meta:
        verbose_name_plural = 'Barangays'
        ordering = ['barangay_name']

    def __str__(self):
        return self.barangay_name


class WasteType(models.Model):

    CATEGORY_CHOICES = [
        ('biodegradable', 'Biodegradable'),
        ('non_biodegradable', 'Non-Biodegradable'),
        ('recyclable', 'Recyclable'),
        ('hazardous', 'Hazardous'),
    ]

    waste_name = models.CharField(max_length=100, unique=True)

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES,
        null=True, blank=True
    )

    class Meta:
        ordering = ['category', 'waste_name']

    def __str__(self):
        return f"{self.waste_name} ({self.get_category_display()})"


class WasteCollection(models.Model):

    UNIT_CHOICES = [
        ('kg', 'Kilograms'),
    ]

    WEATHER_CHOICES = [
        ('sunny', 'Sunny'),
        ('rainy', 'Rainy'),
        ('cloudy', 'Cloudy'),
    ]

    barangay = models.ForeignKey(
        'Barangay',
        on_delete=models.CASCADE,
        related_name='collections', null=True, blank=True
    )

    waste_type = models.ForeignKey(
        'WasteType',
        on_delete=models.CASCADE,
        related_name='collections', null=True, blank=True
    )

    collection_date = models.DateField(default=date.today, null=True, blank=True)

    waste_volume = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)], null=True, blank=True
    )

    unit = models.CharField(
        max_length=20,
        choices=UNIT_CHOICES,
        default='kg', null=True, blank=True
    )

    weather_condition = models.CharField(
        max_length=50,
        choices=WEATHER_CHOICES,
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        ordering = ['-collection_date']

    def clean(self):
        if self.collection_date and self.collection_date > date.today():
            raise ValidationError({'collection_date': 'Collection date cannot be in the future.'})

    def __str__(self):
        return f"{self.barangay} — {self.waste_type} ({self.collection_date})"


class Landfill(models.Model):

    landfill_name = models.CharField(max_length=100, null=True, blank=True)

    total_capacity = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)], null=True, blank=True
    )

    current_usage = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)], null=True, blank=True
    )

    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        ordering = ['landfill_name']

    def clean(self):
        if self.current_usage and self.total_capacity:
            if self.current_usage > self.total_capacity:
                raise ValidationError({'current_usage': 'Current usage cannot exceed total capacity.'})

    @property
    def remaining_capacity(self):
        if self.total_capacity is not None and self.current_usage is not None:
            return max(self.total_capacity - self.current_usage, 0)
        return 0

    @property
    def usage_percentage(self):
        if self.total_capacity and self.total_capacity > 0:
            return round((float(self.current_usage) / float(self.total_capacity)) * 100, 1)
        return 0

    @property
    def is_critical(self):
        """Returns True if landfill usage exceeds 85%."""
        return self.usage_percentage >= 85

    def __str__(self):
        return f"{self.landfill_name} ({self.usage_percentage}% used)"

    def save(self, *args, **kwargs):
        is_new = self.pk is None

        super().save(*args, **kwargs)

        # ONLY ADD WHEN NEW RECORD IS CREATED
        if is_new:
            landfill = Landfill.objects.first()  # OR choose logic

            if landfill:
                landfill.current_usage = f"('current_usage') + (self.waste_volume or 0)"
                landfill.save()
    
    def delete(self, *args, **kwargs):
        if self.landfill:
            self.landfill.current_usage = f"('current_usage') - (self.waste_volume or 0)"
            self.landfill.save()

        super().delete(*args, **kwargs)