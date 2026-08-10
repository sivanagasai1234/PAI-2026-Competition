import logging
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings

logger = logging.getLogger('uploads_and_notifications')

class EmailService:
    @staticmethod
    def send_html_email(subject, template_name, context, to_email):
        """
        Sends a professional HTML email with a plaintext fallback.
        """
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
            email.send(fail_silently=False)
            
            logger.info(f"Email successfully sent to {to_email} with subject: '{subject}'")
            return True
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}. Error: {str(e)}")
            return False

    @classmethod
    def send_registration_email(cls, user, payment_url):
        subject = "Complete Your PAI Academy Registration"
        template_name = "emails/registration.html"
        context = {
            'user': user,
            'payment_url': payment_url,
            'brand_name': "PAI Academy"
        }
        return cls.send_html_email(subject, template_name, context, user.email)

    @classmethod
    def send_payment_success_email(cls, user, payment):
        subject = "Payment Confirmed! Your PAI Academy Account is Active"
        template_name = "emails/payment_success.html"
        context = {
            'user': user,
            'payment': payment,
            'brand_name': "PAI Academy"
        }
        return cls.send_html_email(subject, template_name, context, user.email)

    @classmethod
    def send_image_upload_email(cls, user):
        subject = "Audition Photos Successfully Uploaded - PAI Academy"
        template_name = "emails/image_upload.html"
        context = {
            'user': user,
            'brand_name': "PAI Academy"
        }
        return cls.send_html_email(subject, template_name, context, user.email)
