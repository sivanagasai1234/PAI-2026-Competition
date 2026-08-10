from django.urls import path
from home.views import (
    LandingPageView, RegisterView, VerifyOtpView, LoginView, LogoutView,
    PaymentCheckoutView, PaymentSuccessView, PaymentFailureView,
    DashboardHomeView, ProfileView, UploadImagesView, MyGalleryView,
    PaymentHistoryView, ForgotPasswordView, ResetPasswordView, ResendOtpView
)

app_name = 'home'

urlpatterns = [
    path('', LandingPageView.as_view(), name='landing'),
    path('register/', RegisterView.as_view(), name='register'),
    path('verify-otp/', VerifyOtpView.as_view(), name='verify_otp'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('payment/', PaymentCheckoutView.as_view(), name='payments'),
    path('payment/success/', PaymentSuccessView.as_view(), name='payment_success'),
    path('payment/failure/', PaymentFailureView.as_view(), name='payment_failure'),
    path('dashboard/', DashboardHomeView.as_view(), name='dashboard'),
    path('profile/', ProfileView.as_view(), name='profile'),
    path('upload/', UploadImagesView.as_view(), name='upload'),
    path('images/', MyGalleryView.as_view(), name='images'),
    path('payment/history/', PaymentHistoryView.as_view(), name='payment_history'),
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot_password'),
    path('reset-password/', ResetPasswordView.as_view(), name='reset_password'),
    path('resend-otp/', ResendOtpView.as_view(), name='resend_otp'),
]
