from django.db.models.signals import post_migrate
from django.dispatch import receiver
from django.utils import timezone
import datetime
from home.models import Utilities, EventDuration

@receiver(post_migrate)
def initialize_utility_parameters(sender, **kwargs):
    """
    Signal handler to initialize default Utilities and EventDuration records when migrations complete.
    """
    if sender.name == 'home':
        # Initialize/update Utilities
        Utilities.objects.update_or_create(
            id=1,
            defaults={
                'min_file_size': 2.00,
                'max_file_size': 10.00,
                'amount': 1.00  # 1.00 INR as requested
            }
        )
        
        # Initialize/update EventDuration
        start_date = timezone.make_aware(datetime.datetime(2026, 8, 7, 0, 0, 0))
        end_date = timezone.make_aware(datetime.datetime(2026, 8, 12, 23, 59, 59))
        
        EventDuration.objects.update_or_create(
            event_id=1,
            defaults={
                'start_date': start_date,
                'end_date': end_date
            }
        )
        
        print("Default 'Utilities' and 'EventDuration' records initialized/updated via post_migrate signal.")
