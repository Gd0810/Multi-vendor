from django.db.models.signals import pre_save
from django.dispatch import receiver
from .models import Vendor
from accounts.utils.email_thread import send_async_email

@receiver(pre_save, sender=Vendor)
def notify_vendor_approval(sender, instance, **kwargs):
    if not instance.pk:
        return  # Skip if it's a new vendor (no change yet)

    try:
        previous = Vendor.objects.get(pk=instance.pk)
    except Vendor.DoesNotExist:
        return

    # Check if `is_approved` changed from False → True
    if not previous.is_approved and instance.is_approved:
        print("[⚠️] Vendor approved via admin form")
        
        subject = "Vendor Approved"
        message = f"Hello {instance.user.username}, your vendor account has been approved!"
        from_email = "admin@example.com"
        to_list = [instance.user.email]

        send_async_email(subject, message, from_email, to_list)
