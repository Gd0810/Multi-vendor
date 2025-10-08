from django.contrib import admin
from .models import CustomUser, Vendor
from django.core.mail import send_mail, EmailMultiAlternatives
from django.utils.html import format_html
from django.contrib import messages
import logging
import time

# Set up logging
logger = logging.getLogger(__name__)

@admin.register(CustomUser)
class CustomUserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'phone_number')
    search_fields = ('username', 'email')

from django.contrib import admin
from .models import Vendor
from accounts.utils.email_thread import send_async_email  # import if needed here

# ✅ 1. Define the function FIRST
def approve_vendor(modeladmin, request, queryset):
    print("[⚠️] approve_vendor called!")  # Debug line

    for vendor in queryset:
        vendor.is_approved = True
        vendor.save()

        print("[📧] Attempting to send email to:", vendor.user.email)

        subject = "Vendor Approved"
        message = f"Hello {vendor.user.username}, your vendor account has been approved!"
        from_email = "admin@example.com"
        to_list = [vendor.user.email]

        send_async_email(subject, message, from_email, to_list)

approve_vendor.short_description = "Approve selected vendors"

# ✅ 2. Register admin after the function is defined
@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ['user', 'is_approved']
    actions = [approve_vendor]
