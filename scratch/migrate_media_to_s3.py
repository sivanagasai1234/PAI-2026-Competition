import os
import sys
import django

# Set up Django environment
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.conf import settings
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from home.models import UploadedImage

def migrate_images():
    print("Starting S3 Object Storage migration for legacy image files...")
    
    # Filter images that are not yet migrated (i.e. path doesn't start with 'uploads/')
    legacy_images = UploadedImage.objects.exclude(image_path__startswith='uploads/')
    
    total = legacy_images.count()
    print(f"Found {total} legacy database records to evaluate.")
    
    migrated_count = 0
    missing_count = 0

    for idx, img in enumerate(legacy_images, 1):
        print(f"[{idx}/{total}] Processing Image ID {img.img_id} (Path: {img.image_path})...")
        
        # Check if legacy file exists in local media root
        local_file_path = os.path.join(settings.MEDIA_ROOT, img.image_path)
        if not os.path.exists(local_file_path):
            print(f"  WARNING: Local file not found at {local_file_path}. Skipping.")
            missing_count += 1
            continue
            
        # Determine the target structured path
        created_time = img.created_at
        year = created_time.strftime('%Y')
        month = created_time.strftime('%m')
        filename = os.path.basename(img.image_path)
        target_path = f"uploads/images/{year}/{month}/{filename}"
        
        # Upload to default_storage (S3 if active, or local ConfigurableStorage copy)
        try:
            if default_storage.exists(target_path):
                print(f"  Target path {target_path} already exists in storage. Updating reference.")
            else:
                with open(local_file_path, 'rb') as f:
                    content = ContentFile(f.read())
                    default_storage.save(target_path, content)
                print(f"  Uploaded file successfully to S3: {target_path}")
            
            # Update database reference
            img.image_path = target_path
            img.save(update_fields=['image_path'])
            migrated_count += 1
            
        except Exception as e:
            print(f"  ERROR migrating Image ID {img.img_id}: {str(e)}")

    print("\n--- Migration Complete ---")
    print(f"Successfully migrated: {migrated_count}")
    print(f"Missing local files: {missing_count}")
    print(f"Total processed: {total}")

if __name__ == '__main__':
    migrate_images()
