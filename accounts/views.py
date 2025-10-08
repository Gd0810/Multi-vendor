from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from .forms import UserRegistrationForm, VendorApplicationForm
from .models import CustomUser, Vendor
from django.core.mail import send_mail, EmailMultiAlternatives
from django.utils.html import format_html
import random
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
import logging
import time

# Set up logging
logger = logging.getLogger(__name__)

otp_storage = {}

def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, 'Registration successful! You can now log in.')
            return redirect('accounts:login')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = UserRegistrationForm()
    return render(request, 'accounts/register.html', {'form': form})

def login_user(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('store:index')
        else:
            messages.error(request, 'Invalid username or password.')
    return render(request, 'accounts/login.html')

def logout_user(request):
    logout(request)
    return redirect('accounts:login')

def forgot_password(request):
    if request.method == 'POST':
        email = request.POST['email']
        user = CustomUser.objects.filter(email=email).first()
        if user:
            otp = random.randint(100000, 999999)
            otp_storage[email] = otp

            subject = "Password Reset OTP"
            text_content = f"Hi {user.username}, Your OTP for resetting the password is: {otp}"
            html_content = format_html(
                """
                <p>From Electro Mart User Authentication Team</p>
                <p>Hi <strong>{}</strong>, Your OTP for resetting the password is:</p>
                <h2 style="color: #0DA487; font-size: 50px; display: flex; justify-content: center; font-weight: bold;">{}</h2>
                <p>Please enter this OTP to reset your password.</p>
                """,
                user.username, otp
            )

            try:
                email_message = EmailMultiAlternatives(subject, text_content, 'no-reply@VelloreCart.com', [email])
                email_message.attach_alternative(html_content, "text/html")
                email_message.send()
                logger.info(f"OTP email sent to {email}")
                messages.success(request, 'OTP has been sent to your Gmail')
                return redirect('accounts:reset_password')
            except Exception as e:
                logger.error(f"Failed to send OTP email to {email}: {str(e)}")
                messages.error(request, f'Failed to send OTP email: {str(e)}')
        else:
            messages.error(request, 'Email not found.')
    return render(request, 'accounts/forgot_password.html')

def reset_password(request):
    if request.method == 'POST':
        email = request.POST['email']
        otp = int(request.POST['otp'])
        new_password = request.POST['new_password']
        confirm_password = request.POST['confirm_password']

        if email in otp_storage and otp_storage[email] == otp:
            if new_password == confirm_password:
                user = CustomUser.objects.get(email=email)
                user.set_password(new_password)
                user.save()
                del otp_storage[email]
                messages.success(request, 'Password reset successfully!')
                return redirect('accounts:login')
            else:
                messages.error(request, 'Passwords do not match.')
        else:
            messages.error(request, 'Invalid OTP.')
    return render(request, 'accounts/reset_password.html')

@login_required
def become_vendor(request):
    if hasattr(request.user, 'vendor_profile') and request.user.vendor_profile.is_approved:
        messages.info(request, 'You are already a vendor.')
        return redirect('store:vendor_dashboard')
    if request.method == 'POST':
        form = VendorApplicationForm(request.POST)
        if form.is_valid():
            vendor = form.save(commit=False)
            vendor.user = request.user
            vendor.save()
            messages.success(request, 'Your vendor application has been submitted and is pending admin approval.')
            return redirect('store:index')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = VendorApplicationForm()
    return render(request, 'accounts/become_vendor.html', {'form': form})

def approve_vendor(request, vendor_id):
    vendor = Vendor.objects.get(id=vendor_id)
    if request.method == 'POST':
        vendor.is_approved = True
        vendor.save()  # ✅ This will trigger the signal
        messages.success(request, f"Vendor {vendor.user.username} approved.")
        return redirect('admin:accounts_vendor_changelist')
    return render(request, 'accounts/approve_vendor.html', {'vendor': vendor})



