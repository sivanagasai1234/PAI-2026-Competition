import logging
import uuid
import sys
import os
import traceback
import razorpay
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from home.models import Payment, UploadedImage
from home.storage.image_storage import ImageStorageService

logger = logging.getLogger('django')

class EmailService:
    @staticmethod
    def send_html_email(subject, template_name, context, to_email, attachments=None):
        try:
            html_content = render_to_string(template_name, context)
            text_content = strip_tags(html_content)
            from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@photographyaudition.com')
            
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=from_email,
                to=[to_email]
            )
            email.attach_alternative(html_content, "text/html")
            
            if attachments:
                for path in attachments:
                    if os.path.exists(path):
                        email.attach_file(path)
                        
            email.send(fail_silently=False)
            
            print(f"[EMAIL SUCCESS] Successfully sent '{subject}' to {to_email}", file=sys.stdout)
            logger.info(f"Email sent to {to_email}: {subject}")
            return True
        except Exception as e:
            print(f"[EMAIL ERROR] Failed to send email to {to_email} with subject '{subject}': {e}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            logger.error(f"Email failed to {to_email}. Error: {str(e)}")
            return False

    @classmethod
    def send_otp_email(cls, email_address, otp_code):
        return cls.send_html_email(
            "Verify Your Email - OTP Verification Code",
            "home/emails/otp.html",
            {'otp': otp_code, 'brand_name': "PAI Academy"},
            email_address
        )

    @classmethod
    def send_password_reset_otp_email(cls, email_address, otp_code):
        return cls.send_html_email(
            "Password Reset Request - PAI Academy",
            "home/emails/password_reset_otp.html",
            {'otp': otp_code, 'brand_name': "PAI Academy"},
            email_address
        )

    @classmethod
    def send_payment_success_email(cls, user, payment, order_id=None):
        return cls.send_html_email(
            "Payment Confirmed - PAI Academy",
            "home/emails/payment_success.html",
            {
                'user': user,
                'payment': {
                    'id': f"rec_{str(user.userid)[:8]}",
                    'order_id': order_id or "N/A",
                    'payment_id': getattr(payment, 'payment_key', 'N/A'),
                    'amount': getattr(payment, 'paid_amount', '0.00'),
                },
                'brand_name': "PAI Academy"
            },
            user.email
        )

    @classmethod
    def send_payment_failure_email(cls, user, order_id, payment_id, amount):
        return cls.send_html_email(
            "Payment Failed - PAI Academy",
            "home/emails/payment_failure.html",
            {
                'user': user,
                'payment': {
                    'id': f"rec_{str(user.userid)[:8]}",
                    'order_id': order_id or "N/A",
                    'payment_id': payment_id or "N/A",
                    'amount': amount or "0.00",
                },
                'brand_name': "PAI Academy"
            },
            user.email
        )

    @classmethod
    def send_image_upload_email(cls, user):
        images = UploadedImage.objects.filter(user=user, status=1)
        attachments = []
        images_data = []
        for img in images:
            if img.image_path:
                img_path = os.path.join(settings.MEDIA_ROOT, img.image_path)
                attachments.append(img_path)
                
                url = ImageStorageService.get_image_url(img.image_path)
                if url.startswith('/'):
                    url = f"http://127.0.0.1:8000{url}"
                
                images_data.append({
                    'name': img.image_name,
                    'url': url,
                    'description': img.description
                })
        return cls.send_html_email(
            "Images Uploaded Successfully - PAI Academy",
            "home/emails/image_upload.html",
            {
                'user': user,
                'brand_name': "PAI Academy",
                'images_data': images_data
            },
            user.email,
            attachments=attachments
        )


class PaymentService:
    @staticmethod
    def get_razorpay_client():
        key_id = getattr(settings, 'RAZORPAY_KEY', None)
        key_secret = getattr(settings, 'RAZORPAY_SECRET', None)
        if not key_id or not key_secret:
            raise ValidationError("Razorpay keys are not configured.")
        try:
            return razorpay.Client(auth=(key_id, key_secret))
        except Exception as e:
            raise ValidationError(f"Could not initialize Razorpay Client: {str(e)}")

    @classmethod
    def create_order(cls, amount_in_inr, currency='INR', receipt_id=None):
        amount_in_paise = int(amount_in_inr * 100)
        client = cls.get_razorpay_client()
        try:
            print(f"[RAZORPAY LIVE] Sending create_order request: amount={amount_in_paise} paise, currency={currency}", file=sys.stdout)
            order = client.order.create(data={
                'amount': amount_in_paise,
                'currency': currency,
                'receipt': receipt_id or f"receipt_{uuid.uuid4().hex[:8]}",
                'payment_capture': 1
            })
            print(f"[RAZORPAY LIVE] Response order object: {order}", file=sys.stdout)
            return order
        except Exception as e:
            print(f"[RAZORPAY ERROR] Failed to create order: {e}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            raise ValidationError(f"Razorpay order failed: {str(e)}")

    @classmethod
    def verify_signature(cls, razorpay_order_id, razorpay_payment_id, razorpay_signature):
        client = cls.get_razorpay_client()
        try:
            print(f"[RAZORPAY LIVE] Verifying signature for payment_id={razorpay_payment_id}, order_id={razorpay_order_id}", file=sys.stdout)
            client.utility.verify_payment_signature({
                'razorpay_order_id': razorpay_order_id,
                'razorpay_payment_id': razorpay_payment_id,
                'razorpay_signature': razorpay_signature
            })
            print(f"[RAZORPAY LIVE] Signature verified successfully", file=sys.stdout)
            return True
        except Exception as e:
            print(f"[RAZORPAY ERROR] Signature verification failed: {e}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            return False


class ImageService:
    @classmethod
    def save_gallery_images(cls, user, image_one, description_one, image_two, description_two):
        """
        Saves candidate audition images to separate storage layer and records to database.
        """
        # Upload first image
        res1 = ImageStorageService.store_user_image(user, image_one, description_one, 1)
        img1 = UploadedImage.objects.create(
            user=user,
            image_path=res1['image_path'],
            image_name=res1['image_name'],
            description=description_one,
            uploaded_image_size=image_one.size,
            status=1
        )

        # Upload second image
        img2 = None
        if image_two:
            res2 = ImageStorageService.store_user_image(user, image_two, description_two, 2)
            img2 = UploadedImage.objects.create(
                user=user,
                image_path=res2['image_path'],
                image_name=res2['image_name'],
                description=description_two,
                uploaded_image_size=image_two.size,
                status=1
            )

        import threading
        # Trigger Upload Confirmation Email asynchronously to avoid blocking the HTTP request thread
        threading.Thread(
            target=EmailService.send_image_upload_email,
            args=(user,),
            daemon=True
        ).start()

        return img1, img2
