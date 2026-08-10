from django.contrib import admin
from home.models import User, Payment, Utilities, EventDuration, UploadedImage, EmailVerification, AuditLog, State

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('userid', 'full_name', 'email', 'phone', 'statuscode', 'created_at')
    search_fields = ('email', 'full_name', 'phone')
    list_filter = ('statuscode', 'is_staff', 'is_superuser')

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('payment_id', 'user', 'paid_amount', 'payment_key', 'status', 'timestamp')
    search_fields = ('payment_key', 'user__email')
    list_filter = ('status',)

@admin.register(Utilities)
class UtilitiesAdmin(admin.ModelAdmin):
    list_display = ('id', 'min_file_size', 'max_file_size', 'amount')

@admin.register(State)
class StateAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)

@admin.register(EventDuration)
class EventDurationAdmin(admin.ModelAdmin):
    list_display = ('event_id', 'start_date', 'end_date')

@admin.register(UploadedImage)
class UploadedImageAdmin(admin.ModelAdmin):
    list_display = ('img_id', 'user', 'image_name', 'status', 'created_at')
    search_fields = ('image_name', 'user__email')

@admin.register(EmailVerification)
class EmailVerificationAdmin(admin.ModelAdmin):
    list_display = ('verification_id', 'email', 'otp_hash', 'expires_at', 'verified_at')
    search_fields = ('email',)

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'actor_username', 'action', 'ip_address', 'timestamp')
    search_fields = ('actor_username', 'action', 'description')
    list_filter = ('action', 'actor_type')
