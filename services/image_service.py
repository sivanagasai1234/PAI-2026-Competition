import logging
from django.db import transaction
from apps.gallery.models import Gallery
from utilities.validators import validate_audition_image
from services.email_service import EmailService

logger = logging.getLogger('uploads_and_notifications')

class ImageService:
    @staticmethod
    def handle_gallery_upload(user, image_one, description_one, image_two, description_two):
        """
        Validates, uploads images, and saves/updates the User's Gallery record.
        Runs inside an atomic transaction block.
        """
        # Validate files
        validate_audition_image(image_one)
        validate_audition_image(image_two)
        
        try:
            with transaction.atomic():
                gallery, created = Gallery.objects.get_or_create(user=user)
                
                # Assign files and descriptions
                gallery.image_one = image_one
                gallery.description_one = description_one
                gallery.image_two = image_two
                gallery.description_two = description_two
                
                gallery.save()
                logger.info(f"Gallery updated for user {user.email}")
                
            # Send confirmation email
            EmailService.send_image_upload_email(user)
            return gallery
            
        except Exception as e:
            logger.error(f"Failed to save gallery upload for user {user.email}. Error: {str(e)}")
            raise e
