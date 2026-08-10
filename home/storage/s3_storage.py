import os
import boto3
import mimetypes
from urllib.parse import urljoin
from django.core.files.storage import Storage, FileSystemStorage
from django.utils.deconstruct import deconstructible
from django.conf import settings

@deconstructible
class S3StorageBackend(Storage):
    def __init__(self, endpoint_url, access_key, secret_key, bucket_name, region_name=None, public_url=None, use_ssl=True):
        self.endpoint_url = endpoint_url
        self.access_key = access_key
        self.secret_key = secret_key
        self.bucket_name = bucket_name
        self.region_name = region_name
        self.public_url = public_url
        self.use_ssl = use_ssl

        self.session = boto3.session.Session()
        self.client = self.session.client(
            's3',
            region_name=self.region_name,
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            use_ssl=self.use_ssl
        )

    def _open(self, name, mode='rb'):
        response = self.client.get_object(Bucket=self.bucket_name, Key=name)
        from django.core.files.base import ContentFile
        return ContentFile(response['Body'].read(), name=name)

    def _save(self, name, content):
        content_type, _ = mimetypes.guess_type(name)
        if not content_type:
            content_type = 'binary/octet-stream'

        self.client.put_object(
            Bucket=self.bucket_name,
            Key=name,
            Body=content.read(),
            ContentType=content_type
        )
        return name

    def delete(self, name):
        try:
            self.client.delete_object(Bucket=self.bucket_name, Key=name)
        except Exception:
            pass

    def exists(self, name):
        try:
            self.client.head_object(Bucket=self.bucket_name, Key=name)
            return True
        except Exception:
            return False

    def url(self, name):
        if self.public_url:
            base = self.public_url.rstrip('/') + '/'
            return urljoin(base, name)
        
        endpoint = self.endpoint_url or 'https://s3.amazonaws.com'
        endpoint = endpoint.rstrip('/')
        if 'amazonaws.com' in endpoint:
            region_str = f".{self.region_name}" if self.region_name else ""
            return f"https://{self.bucket_name}.s3{region_str}.amazonaws.com/{name}"
        else:
            return f"{endpoint}/{self.bucket_name}/{name}"


@deconstructible
class ConfigurableStorage(Storage):
    def __init__(self, **kwargs):
        self.endpoint_url = os.environ.get('OBJECT_STORAGE_ENDPOINT')
        self.access_key = os.environ.get('OBJECT_STORAGE_ACCESS_KEY')
        self.secret_key = os.environ.get('OBJECT_STORAGE_SECRET_KEY')
        self.bucket_name = os.environ.get('OBJECT_STORAGE_BUCKET')
        
        # If credentials are not provided, fall back to default FileSystemStorage
        if not (self.endpoint_url and self.access_key and self.secret_key and self.bucket_name):
            self.backend = FileSystemStorage()
        else:
            self.backend = S3StorageBackend(
                endpoint_url=self.endpoint_url,
                access_key=self.access_key,
                secret_key=self.secret_key,
                bucket_name=self.bucket_name,
                region_name=os.environ.get('OBJECT_STORAGE_REGION'),
                public_url=os.environ.get('OBJECT_STORAGE_PUBLIC_URL'),
                use_ssl=os.environ.get('OBJECT_STORAGE_USE_SSL', 'true').lower() == 'true'
            )

    def _open(self, name, mode='rb'):
        return self.backend._open(name, mode)

    def _save(self, name, content):
        return self.backend._save(name, content)

    def delete(self, name):
        return self.backend.delete(name)

    def exists(self, name):
        return self.backend.exists(name)

    def url(self, name):
        return self.backend.url(name)
