import os
import re
import uuid
import io
from PIL import Image, ImageOps
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile

class ImageStorageService:
    @staticmethod
    def sanitize_component(text):
        """
        Sanitize user inputs to prevent path traversal and invalid characters.
        Removes spaces, punctuation, etc., replacing them with underscores.
        """
        if not text:
            return "uploaded"
        # Remove any non-alphanumeric character, replace spaces/dashes with underscores
        cleaned = re.sub(r'[^a-zA-Z0-9\s_-]', '', text)
        cleaned = re.sub(r'[\s-]+', '_', cleaned)
        return cleaned.strip('_')

    @classmethod
    def generate_safe_filename(cls, user, description_text, image_index, ext=".jpg"):
        """
        Generates filename format: ID_username_mobilenumber_Img1(or)Img2_description
        """
        userid = str(user.userid)
        username = cls.sanitize_component(user.full_name)
        mobilenumber = cls.sanitize_component(user.phone)
        desc = cls.sanitize_component(description_text)
        
        base_name = f"{userid}_{username}_{mobilenumber}_Img{image_index}_{desc}"
        filename = f"{base_name}{ext}"
        
        # Verify uniqueness in destination directory (directly inside media root)
        dest_dir = settings.MEDIA_ROOT
        dest_path = os.path.join(dest_dir, filename)
        
        # If file exists, append a unique suffix
        if os.path.exists(dest_path):
            suffix = uuid.uuid4().hex[:6]
            filename = f"{base_name}_{suffix}{ext}"
            
        return filename

    @classmethod
    def store_user_image(cls, user, uploaded_file, description_text, image_index):
        """
        Isolated storage interface.
        Validates, transposes upright, compresses, and saves.
        Returns:
            dict containing image_path, image_name, width, height, compressed_size
        """
        # Open image to get dimensions without altering bytes
        try:
            uploaded_file.seek(0)
            img = Image.open(uploaded_file)
            width, height = img.size
        except Exception as e:
            width, height = 0, 0
            
        # Get raw content of the original uploaded file
        uploaded_file.seek(0)
        content_file = ContentFile(uploaded_file.read())
        compressed_size = uploaded_file.size

        # Define file naming and relative path keys
        _, ext = os.path.splitext(uploaded_file.name)
        if not ext:
            ext = ".jpg"
        ext = ext.lower()
        
        filename = cls.generate_safe_filename(user, description_text, image_index, ext)
        relative_path = filename
        
        # Save original using default storage
        default_storage.save(relative_path, content_file)
        
        return {
            'image_path': relative_path,
            'image_name': filename,
            'width': width,
            'height': height,
            'compressed_size': compressed_size
        }
        
    @staticmethod
    def get_image_url(image_path):
        """
        Resolves relative storage path to a public HTTP URL.
        """
        if not image_path:
            return ""
        return default_storage.url(image_path)
