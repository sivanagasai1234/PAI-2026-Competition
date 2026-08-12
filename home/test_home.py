import io
from django.test import TestCase, Client
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from home.models import User, Utilities, Payment, State
from home.utils import validate_strong_password, validate_phone_number

class HomeTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        # Seed default registration fee
        self.rate = Utilities.objects.order_by("-id").first()
        self.state_obj, _ = State.objects.get_or_create(name='Delhi')

        self.user = User.objects.create_user(
            email='testuser@example.com',
            full_name='Test User',
            phone='9999999999',
            password='Password@123',
            pincode='110001',
            city='Delhi',
            state='Delhi',
            address='Test Address'
        )

    def test_validators(self):
        # Valid phone numbers
        validate_phone_number('9999999999')
        # Invalid phone should raise
        with self.assertRaises(Exception):
            validate_phone_number('1234')

        # Strong passwords check
        validate_strong_password('P@ssword2026')
        with self.assertRaises(Exception):
            validate_strong_password('short')

    def test_landing_page(self):
        response = self.client.get(reverse('home:landing'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '1.00')

    def test_registration_flow_pending_redirect(self):
        # Unpaid duplicate email should redirect to payments checkout
        response = self.client.post(reverse('home:register'), {
            'full_name': 'New User',
            'email': 'testuser@example.com',
            'phone': '8888888888',
            'password': 'Password@123',
            'confirm_password': 'Password@123',
            'door_no': '123',
            'apartment_lane': 'Test Lane',
            'location': 'Test Location',
            'honours': 'FIIPC, ARPS, AFIP',
            'state': self.state_obj.id,
            'city': 'Delhi',
            'pincode': '110001'
        })
        self.assertRedirects(response, reverse('home:verify_otp'))

    def test_registration_flow_paid_redirect(self):
        # Set participant as paid
        Payment.objects.create(
            user=self.user,
            paid_amount=1.00,
            status='SUCCESS',
            payment_key='pay_mock_init'
        )
        self.user.statuscode = 1
        self.user.save()
        
        # Paid duplicate email should redirect to login
        response = self.client.post(reverse('home:register'), {
            'full_name': 'New User',
            'email': 'testuser@example.com',
            'phone': '8888888888',
            'password': 'Password@123',
            'confirm_password': 'Password@123',
            'door_no': '123',
            'apartment_lane': 'Test Lane',
            'location': 'Test Location',
            'honours': 'FIIPC, ARPS, AFIP',
            'state': self.state_obj.id,
            'city': 'Delhi',
            'pincode': '110001'
        })
        self.assertRedirects(response, reverse('home:login'))

    def test_image_optimizations(self):
        # Allow tiny images in this test
        if self.rate:
            self.rate.min_file_size = 0.00
            self.rate.save()

        # Create a mock image file
        file_io = io.BytesIO()
        image = Image.new('RGB', (800, 800), 'white')
        image.save(file_io, 'JPEG')
        file_io.seek(0)
        
        img_file = SimpleUploadedFile(
            "test_image.jpg", 
            file_io.read(), 
            content_type="image/jpeg"
        )
        
        # Test validation helper directly
        from home.utils import validate_audition_image
        validate_audition_image(img_file)
        self.assertTrue(True)

    def test_registration_phone_uniqueness_statuscode(self):
        from home.forms import RegistrationForm
        # Inactive user phone (statuscode = 0) can be reused
        self.user.statuscode = 0
        self.user.save()
        
        form = RegistrationForm(data={
            'full_name': 'New Candidate',
            'email': 'newcandidate@example.com',
            'phone': '9999999999', # Same as self.user
            'password': 'Password@123',
            'confirm_password': 'Password@123',
            'door_no': '123',
            'apartment_lane': 'Test Lane',
            'location': 'Test Location',
            'honours': 'FIIPC, ARPS, AFIP',
            'state': self.state_obj.id,
            'city': 'Delhi',
            'pincode': '110001'
        })
        self.assertTrue(form.is_valid(), form.errors)

        # Active user phone (statuscode = 1) cannot be reused
        self.user.statuscode = 1
        self.user.save()
        
        form2 = RegistrationForm(data={
            'full_name': 'New Candidate',
            'email': 'newcandidate2@example.com',
            'phone': '9999999999', # Same as self.user
            'password': 'Password@123',
            'confirm_password': 'Password@123',
            'door_no': '123',
            'apartment_lane': 'Test Lane',
            'location': 'Test Location',
            'honours': 'FIIPC, ARPS, AFIP',
            'state': self.state_obj.id,
            'city': 'Delhi',
            'pincode': '110001'
        })
        self.assertFalse(form2.is_valid())
        self.assertIn('User already exist with this same 9999999999', form2.errors['phone'][0])

    def test_post_event_login_and_upload(self):
        from django.utils import timezone
        from home.models import EventDuration
        
        # End the event
        event = EventDuration.objects.order_by("-event_id").first()
        if event:
            event.start_date = timezone.now() - timezone.timedelta(days=2)
            event.end_date = timezone.now() - timezone.timedelta(days=1)
            event.save()

        # Try to login - should succeed
        self.client.login(username='testuser@example.com', password='Password@123')
        
        # Try to access upload page - should redirect with "Event is closed, you can't upload"
        response = self.client.get(reverse('home:upload'), follow=True)
        messages = list(response.context['messages'])
        self.assertTrue(any(m.message == "Event is closed, you can't upload" for m in messages))
