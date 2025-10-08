from django import forms
from .models import CustomUser, Vendor
from django.contrib.auth.forms import UserCreationForm
import re

class UserRegistrationForm(UserCreationForm):
    class Meta:
        model = CustomUser
        fields = ['username', 'email', 'phone_number', 'password1', 'password2', 'photo']

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if CustomUser.objects.filter(email=email).exists():
            raise forms.ValidationError('This email address is already registered.')
        return email

class VendorApplicationForm(forms.ModelForm):
    class Meta:
        model = Vendor
        fields = ['company_name', 'gst_number']

    def clean_gst_number(self):
        gst_number = self.cleaned_data.get('gst_number')
        if not re.match(r'^[0-9A-Z]{15}$', gst_number):
            raise forms.ValidationError('GST number must be 15 alphanumeric characters.')
        if Vendor.objects.filter(gst_number=gst_number).exists():
            raise forms.ValidationError('This GST number is already registered.')
        return gst_number