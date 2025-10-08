from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.login_user, name='login'),
    path('logout/', views.logout_user, name='logout'),
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('reset-password/', views.reset_password, name='reset_password'),
    path('become-vendor/', views.become_vendor, name='become_vendor'),
    path('approve-vendor/<int:vendor_id>/', views.approve_vendor, name='approve_vendor'),
]