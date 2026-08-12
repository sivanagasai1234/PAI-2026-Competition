from django.test import TestCase, Client
from django.urls import reverse
from home.models import User, Utilities, AuditLog

class MasterTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        
        # Provision admin
        self.admin = User.objects.create_superuser(
            email='admin@gmail.com',
            full_name='Master Admin',
            phone='+910000000000',
            password='admin@123'
        )
        
        # Provision a participant
        self.participant = User.objects.create_user(
            email='participant@example.com',
            full_name='Participant User',
            phone='+919999999999',
            password='Password@123'
        )

    def test_admin_authentication_and_protection(self):
        # Accessing dashboard without login should redirect
        response = self.client.get(reverse('master:dashboard'))
        self.assertRedirects(response, f"{reverse('master:login')}?next={reverse('master:dashboard')}")

        # Valid login
        response = self.client.post(reverse('master:login'), {
            'username': 'admin@gmail.com',
            'password': 'admin@123'
        })
        self.assertRedirects(response, reverse('master:dashboard'))

    def test_user_activation_deactivation_flow(self):
        self.client.login(email='admin@gmail.com', password='admin@123')
        
        # Deactivate
        response = self.client.get(reverse('master:user_deactivate', args=[self.participant.userid]))
        self.assertRedirects(response, reverse('master:user_detail', args=[self.participant.userid]))
        self.participant.refresh_from_db()
        self.assertEqual(self.participant.statuscode, 0)

        # Activate
        response = self.client.get(reverse('master:user_activate', args=[self.participant.userid]))
        self.assertRedirects(response, reverse('master:user_detail', args=[self.participant.userid]))
        self.participant.refresh_from_db()
        self.assertEqual(self.participant.statuscode, 1)

    def test_payment_rate_adjustment_history(self):
        rate = Utilities.objects.order_by("-id").first()
        
        # Perform adjustment post
        self.client.post(reverse('master:login'), {'username': 'admin@gmail.com', 'password': 'admin@123'})
        response = self.client.post(reverse('master:payment_rate_edit', args=[rate.id]), {
            'amount': '10.00',
            'min_file_size': '2.0',
            'max_file_size': '5.0',
            'max_honours': '3',
            'reason': 'Adjusted fee to 10 INR'
        })
        self.assertRedirects(response, reverse('master:payment_rates'))
        
        # Verify rate update
        rate.refresh_from_db()
        self.assertEqual(rate.amount, 10.00)
        self.assertEqual(rate.min_file_size, 2.00)
        self.assertEqual(rate.max_file_size, 5.00)
        self.assertEqual(rate.max_honours, 3)
        
        # Verify history row created in AuditLog
        history_count = AuditLog.objects.filter(action='UTILITY_UPDATE').count()
        self.assertEqual(history_count, 1)
