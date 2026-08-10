from django.urls import path
from django.views.generic import RedirectView
from master.views import (
    MasterLoginView, MasterLogoutView, MasterDashboardView,
    UserListView, BulkUserActionView, UserDetailView,
    UserActivateView, UserDeactivateView, UserDeleteView,
    DownloadUserImagesView, DownloadCenterView, PaymentListView,
    PaymentRateListView, PaymentRateEditView, EventDurationEditView,
    PaymentRateHistoryListView, AuditLogListView, AdminLogListView
)

app_name = 'master'

urlpatterns = [
    path('', RedirectView.as_view(url='login/', permanent=False, query_string=True)),
    path('login/', MasterLoginView.as_view(), name='login'),
    path('logout/', MasterLogoutView.as_view(), name='logout'),
    path('dashboard/', MasterDashboardView.as_view(), name='dashboard'),
    path('users/', UserListView.as_view(), name='users'),
    path('users/bulk/', BulkUserActionView.as_view(), name='bulk_action'),
    path('users/<int:pk>/', UserDetailView.as_view(), name='user_detail'),
    path('users/<int:pk>/activate/', UserActivateView.as_view(), name='user_activate'),
    path('users/<int:pk>/deactivate/', UserDeactivateView.as_view(), name='user_deactivate'),
    path('users/<int:pk>/delete/', UserDeleteView.as_view(), name='user_delete'),
    path('users/<int:pk>/images/download/', DownloadUserImagesView.as_view(), name='download_user_images'),
    path('downloads/', DownloadCenterView.as_view(), name='downloads'),
    path('payments/', PaymentListView.as_view(), name='payments'),
    path('payment-rates/', PaymentRateListView.as_view(), name='payment_rates'),
    path('payment-rates/<int:pk>/edit/', PaymentRateEditView.as_view(), name='payment_rate_edit'),
    path('event-duration/<int:pk>/edit/', EventDurationEditView.as_view(), name='event_duration_edit'),
    path('payment-rates/history/', PaymentRateHistoryListView.as_view(), name='payment_rate_history'),
    path('logs/', AuditLogListView.as_view(), name='logs'),
    path('admin-logs/', AdminLogListView.as_view(), name='admin_logs'),
]
