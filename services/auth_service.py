import logging
from django.db import transaction
from django.contrib.auth import authenticate
from apps.accounts.models import User
from apps.accounts.choices import RegistrationStatus, PaymentStatus
from django.core.exceptions import ValidationError

logger = logging.getLogger('authentication')

class AuthService:
    @staticmethod
    def register_user(full_name, email, phone_number, address, state, city, password):
        """
        Creates an inactive user account.
        Runs inside an atomic transaction to ensure integrity.
        """
        # Trim whitespace
        full_name = full_name.strip()
        email = email.strip().lower()
        phone_number = phone_number.strip()
        address = address.strip()
        state = state.strip()
        city = city.strip()
        
        # Check uniqueness
        if User.objects.filter(email=email).exists():
            raise ValidationError("An account with this email already exists.")
            
        if User.objects.filter(phone_number=phone_number).exists():
            raise ValidationError("An account with this phone number already exists.")
            
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=email,
                    full_name=full_name,
                    phone_number=phone_number,
                    address=address,
                    state=state,
                    city=city,
                    password=password,
                    is_active=False,
                    registration_status=RegistrationStatus.PENDING,
                    payment_status=PaymentStatus.PENDING
                )
                logger.info(f"New user registered: {user.email} (Inactive)")
                return user
        except Exception as e:
            logger.error(f"Error during registration of {email}: {str(e)}")
            raise ValidationError(f"Registration failed: {str(e)}")

    @staticmethod
    def authenticate_user(email, password):
        """
        Authenticates a user via Django's auth system.
        """
        email = email.strip().lower()
        user = authenticate(email=email, password=password)
        if user:
            logger.info(f"Successful authentication for {email}")
        else:
            logger.warning(f"Failed authentication attempt for {email}")
        return user
