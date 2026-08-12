import re
import os
from django.core.exceptions import ValidationError
from PIL import Image

PHONE_REGEX = re.compile(r'^\+?1?[0-9]{9,15}$')

def validate_phone_number(value):
    if not PHONE_REGEX.match(value):
        raise ValidationError("Phone number must be entered in the format: '+999999999'. Up to 15 digits allowed.")

def validate_strong_password(value):
    if len(value) < 6:
        raise ValidationError("Password must be at least 6 characters.")

def validate_audition_image(file):
    # Check extension
    ext = os.path.splitext(file.name)[1].lower()
    valid_extensions = ['.jpg', '.jpeg']
    if ext not in valid_extensions:
        raise ValidationError("Only JPG and JPEG image files are allowed.")
    
    # Check file size dynamically from Utilities config in MB
    from home.models import Utilities
    utility = Utilities.objects.order_by("-id").first()
    if not utility:
        raise ValidationError("System configuration error: Audition limits not found in database.")
    
    min_file_size = utility.min_file_size
    max_file_size = utility.max_file_size
    
    min_size_bytes = int(min_file_size * 1024 * 1024)
    max_size_bytes = int(max_file_size * 1024 * 1024)
    
    if file.size < min_size_bytes:
        raise ValidationError(f"File size must be at least {min_file_size} MB.")
    if file.size > max_size_bytes:
        raise ValidationError(f"File size must not exceed {max_file_size} MB.")
        
    # Check Image MIME and integrity using Pillow
    try:
        file.seek(0)
        img = Image.open(file)
        if img.format not in ('JPEG', 'MPO'):
            raise ValidationError("This image format is not supported. Only JPG and JPEG image files are allowed.")
            
        img.verify()
        file.seek(0)
    except ValidationError:
        raise
    except Exception:
        raise ValidationError("Only JPG and JPEG image files are allowed.")
    finally:
        file.seek(0)


def get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def parse_client_info(request):
    user_agent = request.META.get('HTTP_USER_AGENT', '')
    ip_address = get_client_ip(request)
    
    # OS Detection
    os_name = 'Unknown'
    if 'Windows' in user_agent:
        os_name = 'Windows'
    elif 'Macintosh' in user_agent or 'Mac OS' in user_agent:
        os_name = 'macOS'
    elif 'Android' in user_agent:
        os_name = 'Android'
    elif 'iPhone' in user_agent or 'iPad' in user_agent:
        os_name = 'iOS'
    elif 'Linux' in user_agent:
        os_name = 'Linux'
        
    # Browser Detection
    browser = 'Unknown'
    if 'Chrome' in user_agent and 'Safari' in user_agent:
        browser = 'Chrome'
    elif 'Safari' in user_agent and 'Chrome' not in user_agent:
        browser = 'Safari'
    elif 'Firefox' in user_agent:
        browser = 'Firefox'
    elif 'Edge' in user_agent or 'Edg' in user_agent:
        browser = 'Edge'
    elif 'MSIE' in user_agent or 'Trident' in user_agent:
        browser = 'Internet Explorer'
        
    # Device Detection
    device = 'Desktop'
    if any(m in user_agent for m in ['Mobi', 'Android', 'iPhone', 'iPad']):
        device = 'Mobile'
        if 'iPad' in user_agent or ('Android' in user_agent and 'Mobi' not in user_agent):
            device = 'Tablet'
            
    # Approximate Location (Sandbox offline mode safe)
    location = 'Local/Loopback'
    if ip_address and ip_address != '127.0.0.1' and ip_address != '::1':
        location = 'India'  # Default geolocation representation
        
    return {
        'ip_address': ip_address,
        'user_agent': user_agent,
        'operating_system': os_name,
        'browser': browser,
        'device': device,
        'location': location
    }


def create_audit_log(request, action, description, target_user=None, metadata=None):
    """
    Creates an append-only AuditLog database row.
    """
    from home.models import AuditLog
    actor = request.user if request and request.user.is_authenticated else None
    
    client_info = parse_client_info(request) if request else {
        'ip_address': '127.0.0.1',
        'user_agent': 'System/Command',
        'operating_system': 'Server',
        'browser': 'System',
        'device': 'Server',
        'location': 'Local/Loopback'
    }
    
    actor_username = actor.email if actor else 'Anonymous'
    actor_type = 'ADMIN' if (actor and (actor.is_staff or actor.is_superuser)) else 'USER'
    
    target_id = str(target_user.userid) if target_user else None
    target_username = target_user.email if target_user else None
    target_type = 'User' if target_user else None
    
    req_method = request.method if request else 'SYSTEM'
    req_path = request.path if request else ''
    
    return AuditLog.objects.create(
        actor=actor,
        actor_username=actor_username,
        actor_type=actor_type,
        action=action,
        target_type=target_type,
        target_id=target_id,
        target_username=target_username,
        description=description,
        ip_address=client_info['ip_address'],
        user_agent=client_info['user_agent'],
        device=client_info['device'],
        browser=client_info['browser'],
        operating_system=client_info['operating_system'],
        location=client_info['location'],
        request_method=req_method,
        request_path=req_path,
        metadata=metadata
    )

def to_ist(dt):
    """
    Converts a datetime object to Indian Standard Time (IST).
    If naive, assumes it is in IST and makes it aware.
    If aware, converts it to IST.
    """
    if dt is None:
        return None
    import pytz
    from django.utils import timezone
    ist_tz = pytz.timezone('Asia/Kolkata')
    if timezone.is_naive(dt):
        return timezone.make_aware(dt, ist_tz)
    return dt.astimezone(ist_tz)

def is_testing_mode():
    import sys
    return 'test' in sys.argv or any('test' in arg for arg in sys.argv)

def base64url_encode(data: bytes) -> str:
    import base64
    return base64.urlsafe_b64encode(data).decode('utf-8').replace('=', '')

def base64url_decode(data: str) -> bytes:
    import base64
    padding = '=' * (4 - (len(data) % 4))
    return base64.urlsafe_b64decode(data + padding)

def generate_jwt_token(user_id) -> str:
    import json
    import time
    import hmac
    import hashlib
    from django.conf import settings
    
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {"user_id": str(user_id), "exp": int(time.time()) + 1800}
    
    header_json = json.dumps(header, separators=(',', ':')).encode('utf-8')
    payload_json = json.dumps(payload, separators=(',', ':')).encode('utf-8')
    
    unsigned_token = base64url_encode(header_json) + "." + base64url_encode(payload_json)
    
    signature = hmac.new(
        settings.SECRET_KEY.encode('utf-8'),
        unsigned_token.encode('utf-8'),
        hashlib.sha256
    ).digest()
    
    return unsigned_token + "." + base64url_encode(signature)

def verify_jwt_token(token: str):
    import json
    import time
    import hmac
    import hashlib
    from django.conf import settings
    
    try:
        parts = token.split('.')
        if len(parts) != 3:
            return None
        
        unsigned_token = parts[0] + "." + parts[1]
        signature = base64url_decode(parts[2])
        
        expected_signature = hmac.new(
            settings.SECRET_KEY.encode('utf-8'),
            unsigned_token.encode('utf-8'),
            hashlib.sha256
        ).digest()
        
        if not hmac.compare_digest(signature, expected_signature):
            return None
        
        payload = json.loads(base64url_decode(parts[1]).decode('utf-8'))
        if time.time() > payload.get('exp', 0):
            return None  # Expired
            
        return payload.get('user_id')
    except Exception:
        return None


def get_ist_now():
    """
    Returns the current date and time in Asia/Kolkata (IST).
    """
    from zoneinfo import ZoneInfo
    from django.utils import timezone
    ist_tz = ZoneInfo('Asia/Kolkata')
    return timezone.now().astimezone(ist_tz)


def convert_to_ist(dt):
    """
    Converts a datetime object to Asia/Kolkata (IST).
    """
    if not dt:
        return None
    from zoneinfo import ZoneInfo
    from django.utils import timezone
    ist_tz = ZoneInfo('Asia/Kolkata')
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.utc)
    return dt.astimezone(ist_tz)
