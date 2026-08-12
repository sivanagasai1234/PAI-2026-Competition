import uuid
from django.db import models
from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin

class UserManager(BaseUserManager):
    def create_user(self, email, full_name, phone, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        if not phone:
            raise ValueError('The Phone field must be set')
        
        email = self.normalize_email(email)
        user = self.model(
            email=email,
            full_name=full_name,
            phone=phone,
            **extra_fields
        )
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
            
        user.save(using=self._db)
        return user

    def create_superuser(self, email, full_name, phone, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('statuscode', 1)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(email, full_name, phone, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    userid = models.BigAutoField(primary_key=True)
    pid = models.IntegerField(unique=True, null=True, blank=True)
    full_name = models.CharField(max_length=150)
    honours = models.CharField(max_length=255, blank=True, null=True)
    email = models.EmailField(max_length=255, unique=True, db_index=True)
    phone = models.CharField(max_length=20, db_index=True)
    password = models.CharField(max_length=255)
    address = models.TextField()
    state = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    pincode = models.CharField(max_length=10)
    
    # 0 = Inactive / payment not completed, 1 = Active / payment completed
    statuscode = models.SmallIntegerField(default=0, db_index=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name', 'phone']

    def save(self, *args, **kwargs):
        if not self.pid:
            max_pid = User.objects.aggregate(max_pid=models.Max('pid'))['max_pid']
            if max_pid is not None:
                self.pid = max_pid + 1
            else:
                self.pid = 100
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'users'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.full_name} ({self.email})"

    @property
    def is_active(self):
        # Django internal compatibility flag mapping (soft deletion and active status)
        return not self.is_deleted

    @property
    def is_paid(self):
        if self.is_superuser or self.is_staff:
            return True
        return self.statuscode == 1 and self.payments.filter(status='SUCCESS').exists()


class Payment(models.Model):
    payment_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column="userid",
        related_name="payments"
    )
    paid_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )
    payment_key = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
        db_index=True
    )
    status = models.CharField(
        max_length=30,
        db_index=True
    )
    timestamp = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    class Meta:
        db_table = 'payment'
        ordering = ['-timestamp']

    def __str__(self):
        return f"Payment {self.payment_id} - User {self.user.email} ({self.status})"


class Utilities(models.Model):
    id = models.BigAutoField(primary_key=True)
    min_file_size = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=2.00
    )
    max_file_size = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=10.00
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )
    max_honours = models.IntegerField(
        default=3
    )

    class Meta:
        db_table = 'utilities'

    def __str__(self):
        return f"Utilities config {self.id} (Fee: {self.amount} INR, Range: {self.min_file_size} MB - {self.max_file_size} MB)"


class EventDuration(models.Model):
    event_id = models.BigAutoField(primary_key=True)
    start_date = models.DateTimeField(db_index=True)
    end_date = models.DateTimeField(db_index=True)

    class Meta:
        db_table = 'event_duration'
        ordering = ['-event_id']

    def __str__(self):
        return f"Event {self.event_id} ({self.start_date} to {self.end_date})"


class UploadedImage(models.Model):
    img_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column="user_id",
        related_name="uploaded_images"
    )
    image_path = models.CharField(
        max_length=500
    )
    image_name = models.CharField(
        max_length=255
    )
    description = models.TextField(
        null=True,
        blank=True
    )
    status = models.SmallIntegerField(
        default=1,
        db_index=True
    )
    uploaded_image_size = models.BigIntegerField(
        null=True,
        blank=True
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )
    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        db_table = 'uploaded_images'
        ordering = ['created_at']

    def __str__(self):
        return f"Image {self.img_id} - User {self.user.email}"

    @property
    def image_url(self):
        from home.storage.image_storage import ImageStorageService
        return ImageStorageService.get_image_url(self.image_path)


class EmailVerification(models.Model):
    verification_id = models.BigAutoField(primary_key=True)
    email = models.EmailField(
        max_length=255,
        db_index=True
    )
    otp_hash = models.CharField(
        max_length=255
    )
    expires_at = models.DateTimeField(
        db_index=True
    )
    verified_at = models.DateTimeField(
        null=True,
        blank=True
    )
    attempt_count = models.PositiveIntegerField(
        default=0
    )
    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        db_table = 'email_verification'
        ordering = ['-created_at']

    def __str__(self):
        return f"OTP verification for {self.email}"


class AuditLog(models.Model):
    actor = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='audit_actions'
    )
    actor_username = models.CharField(max_length=255)
    actor_type = models.CharField(max_length=20, default='USER')
    action = models.CharField(max_length=100, db_index=True)
    target_type = models.CharField(max_length=100, blank=True, null=True)
    target_id = models.CharField(max_length=255, blank=True, null=True, db_index=True)
    target_username = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField()
    ip_address = models.GenericIPAddressField(blank=True, null=True, db_index=True)
    user_agent = models.TextField(blank=True, null=True)
    device = models.CharField(max_length=100, default='Unknown')
    browser = models.CharField(max_length=100, default='Unknown')
    operating_system = models.CharField(max_length=100, default='Unknown')
    location = models.CharField(max_length=255, default='Unknown')
    request_method = models.CharField(max_length=10, default='GET')
    request_path = models.CharField(max_length=255, default='')
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    metadata = models.JSONField(blank=True, null=True)

    class Meta:
        db_table = 'audit_logs'
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.actor_username} - {self.action} at {self.timestamp}"


class State(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=100, unique=True, db_index=True)

    class Meta:
        db_table = 'states'
        ordering = ['name']

    def __str__(self):
        return self.name
