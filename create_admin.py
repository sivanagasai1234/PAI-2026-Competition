import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from apps.accounts.models import User

email = 'admin@photographyaudition.com'
if not User.objects.filter(email=email).exists():
    User.objects.create_superuser(
        email=email,
        full_name='Audition Administrator',
        phone_number='+919999999999',
        password='AdminPassword@2026'
    )
    print("Superuser created successfully: admin@photographyaudition.com / AdminPassword@2026")
else:
    print("Superuser already exists.")
