from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.exceptions import ValidationError  # Correct import
import re

class CustomUser(AbstractUser):
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    photo = models.ImageField(upload_to='user_photos/', blank=True, null=True)

    class Meta:
        verbose_name = 'Custom User'
        verbose_name_plural = 'Custom Users'

    groups = models.ManyToManyField(
        'auth.Group',
        related_name='customuser_set',
        blank=True,
        help_text='The groups this user belongs to.',
        verbose_name='groups',
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        related_name='customuser_set_permissions',
        blank=True,
        help_text='Specific permissions for this user.',
        verbose_name='user permissions',
    )

class Vendor(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='vendor_profile')
    company_name = models.CharField(max_length=100)
    gst_number = models.CharField(max_length=15, unique=True)
    is_approved = models.BooleanField(default=False)
    applied_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        # Validate GST number (15 characters, alphanumeric)
        if not re.match(r'^[0-9A-Z]{15}$', self.gst_number):
            raise ValidationError('GST number must be 15 alphanumeric characters.')

    def __str__(self):
        return f"{self.user.username} - {self.company_name} ({'Approved' if self.is_approved else 'Pending'})"