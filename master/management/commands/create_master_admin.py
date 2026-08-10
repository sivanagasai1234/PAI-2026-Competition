from django.core.management.base import BaseCommand
from home.models import User

class Command(BaseCommand):
    help = 'Creates or ensures the default master admin user exists.'

    def handle(self, *args, **options):
        email = 'admin@gmail.com'
        password = 'admin@123'
        
        self.stdout.write("Checking for default master admin account...")
        
        admin_user = User.objects.filter(email=email).first()
        if admin_user:
            self.stdout.write(self.style.SUCCESS(f"Master admin '{email}' already exists."))
            return
            
        try:
            User.objects.create_superuser(
                email=email,
                full_name='Master Admin',
                phone='+910000000000',
                password=password,
                is_active=True,
                is_staff=True,
                is_superuser=True,
                statuscode=1
            )
            self.stdout.write(self.style.SUCCESS(f"Successfully created master admin user '{email}' with password '{password}'."))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error creating master admin user: {str(e)}"))
