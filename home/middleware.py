from django.shortcuts import redirect
from django.urls import reverse
from django.contrib import messages
from django.utils import timezone
from django.contrib.auth.models import AnonymousUser
from home.models import EventDuration, Payment, User

class AuditionAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        
        # Bypass Django default Admin site
        if path.startswith('/admin/'):
            return self.get_response(request)
        
        # Bypass static and media files
        if path.startswith('/static/') or path.startswith('/media/'):
            return self.get_response(request)

        # Force anonymous user on login, register, forgot-password, reset-password, and verify-otp routes
        from django.urls import reverse
        auth_exempt_paths = [
            reverse('home:login'),
            reverse('home:register'),
            reverse('home:forgot_password'),
            reverse('home:reset_password'),
            reverse('home:verify_otp'),
            reverse('master:login'),
        ]
        
        is_auth_exempt = any(path.startswith(p) for p in auth_exempt_paths)
        from home.utils import is_testing_mode, verify_jwt_token
        
        is_token_invalid = False
        if is_auth_exempt and not is_testing_mode():
            token = None
            uid = None
            request.user = AnonymousUser()
            request.tab_session_token = None
        else:
            token = request.GET.get('tab_session_token') or request.POST.get('tab_session_token')
            request.tab_session_token = token
            uid = None
            if token:
                uid = verify_jwt_token(token)
                if not uid:
                    is_token_invalid = True
                
            if uid:
                user = User.objects.filter(userid=uid, is_deleted=False).first()
                if user:
                    request.user = user
                else:
                    request.user = AnonymousUser()
            else:
                # Fallback for testing mode where request.user is pre-authenticated by test client
                if not (is_testing_mode() and request.user.is_authenticated):
                    request.user = AnonymousUser()

        # Bypass master admin checks
        if path.startswith('/master/'):
            # Enforce admin authentication check for all master routes except master:login
            if path != reverse('master:login') and not (request.user.is_authenticated and request.user.is_staff):
                redirect_url = f"{reverse('master:login')}?next={path}"
                if is_token_invalid:
                    redirect_url += "&session_expired=1"
                return redirect(redirect_url)
                
            response = self.get_response(request)
            
            # Automatically append tab_session_token to redirect headers if user session is active
            if hasattr(request, 'tab_session_token') and request.tab_session_token and response.status_code in [301, 302, 303, 307, 308]:
                redirect_url = response.get('Location', '')
                if redirect_url and 'tab_session_token=' not in redirect_url:
                    import urllib.parse
                    parsed = urllib.parse.urlparse(redirect_url)
                    if not parsed.netloc or parsed.netloc == request.get_host():
                        separator = '&' if '?' in redirect_url else '?'
                        response['Location'] = f"{redirect_url}{separator}tab_session_token={request.tab_session_token}"

            response['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'
            return response

        # Bypass landing page
        if path == reverse('home:landing'):
            response = self.get_response(request)
            response['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'
            return response

        # 1. Fetch current active event configuration
        event = EventDuration.objects.order_by("-event_id").first()
        now = timezone.now()
        event_active = event and (event.start_date <= now <= event.end_date)
        has_ended = not event or (now > event.end_date)
        has_not_started = event and (now < event.start_date)

        # Enforce exact event checks for registration/login/payment routes
        event_limited_routes = [
            reverse('home:register'),
            reverse('home:verify_otp'),
            reverse('home:payments'),
            reverse('home:payment_success'),
            reverse('home:payment_failure'),
        ]
        is_event_limited = any(path.startswith(route) for route in event_limited_routes)
        if path.startswith(reverse('home:payment_history')):
            is_event_limited = False

        if is_event_limited and has_ended:
            messages.error(request, "The event date has been completed. Registration is no longer available.")
            return redirect('home:landing')

        if path.startswith(reverse('home:register')) and not event_active:
            messages.error(request, "The event date has been completed. Registration is no longer available.")
            return redirect('home:landing')

        # Login is blocked only if the event hasn't started yet
        if path.startswith(reverse('home:login')) and has_not_started:
            messages.error(request, "Login is not available at this time.")
            return redirect('home:landing')

        # Upload is blocked with custom message if the event has ended
        if path.startswith(reverse('home:upload')) and has_ended:
            messages.error(request, "Event is closed, you can't upload")
            return redirect('home:dashboard')

        if path.startswith(reverse('home:upload')) and not event_active:
            messages.error(request, "Image upload is not available at this time.")
            return redirect('home:dashboard')

        # Routes that require event to be active
        restricted_open_routes = [
            reverse('home:verify_otp'),
            reverse('home:payments'),
            reverse('home:dashboard'),
            reverse('home:images'),
            reverse('home:profile'),
        ]

        is_restricted_open = any(path.startswith(route) for route in restricted_open_routes)
        if is_restricted_open and has_not_started:
            messages.error(request, "Contest registrations are currently closed or have expired.")
            return redirect('home:landing')

        restricted_paid_routes = [
            reverse('home:dashboard'),
            reverse('home:upload'),
            reverse('home:images'),
            reverse('home:profile'),
            reverse('home:payment_history'),
        ]

        is_restricted_paid = any(path.startswith(route) for route in restricted_paid_routes)

        if is_restricted_paid:
            # Enforce authentication check
            if not request.user.is_authenticated:
                redirect_url = f"{reverse('home:login')}?next={path}"
                if is_token_invalid:
                    redirect_url += "&session_expired=1"
                return redirect(redirect_url)

            user = request.user
            # Exempt staff and superusers from payment checks
            if not (user.is_staff or user.is_superuser):
                has_success_payment = Payment.objects.filter(user=user, status='SUCCESS').exists()
                if user.statuscode != 1 or not has_success_payment:
                    messages.warning(request, "First pay then only access")
                    return redirect('home:payments')

        response = self.get_response(request)
        
        # Automatically append tab_session_token to redirect headers if user session is active
        if hasattr(request, 'tab_session_token') and request.tab_session_token and response.status_code in [301, 302, 303, 307, 308]:
            redirect_url = response.get('Location', '')
            if redirect_url and 'tab_session_token=' not in redirect_url:
                import urllib.parse
                parsed = urllib.parse.urlparse(redirect_url)
                if not parsed.netloc or parsed.netloc == request.get_host():
                    separator = '&' if '?' in redirect_url else '?'
                    response['Location'] = f"{redirect_url}{separator}tab_session_token={request.tab_session_token}"

        # Disable caching on all dynamic HTML responses to prevent back-button visual leaks and force network validation on enter/refresh
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'
        return response
