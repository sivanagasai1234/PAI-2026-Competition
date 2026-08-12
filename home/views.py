import logging
import hashlib
import random
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.urls import reverse
from django.db import transaction
from django.utils import timezone

from home.models import User, Payment, UploadedImage, Utilities, EventDuration, EmailVerification, AuditLog
from home.forms import RegistrationForm, LoginForm, GalleryUploadForm
from home.utils import create_audit_log
from home.services import PaymentService, EmailService, ImageService
from home.storage.image_storage import ImageStorageService

logger = logging.getLogger('django')

def custom_redirect(target, uid=None, reason=None, purpose=None):
    from home.utils import is_testing_mode, generate_jwt_token
    from django.urls import reverse, NoReverseMatch
    from django.shortcuts import redirect
    if is_testing_mode():
        return redirect(target)
    
    try:
        resolved_target = reverse(target)
    except NoReverseMatch:
        resolved_target = target
        
    params = []
    if uid:
        token = generate_jwt_token(uid)
        params.append(f"tab_session_token={token}")
    if reason:
        import urllib.parse
        params.append(f"reason={urllib.parse.quote(reason)}")
    if purpose:
        params.append(f"purpose={purpose}")
        
    if params:
        separator = '&' if '?' in resolved_target else '?'
        resolved_target = f"{resolved_target}{separator}{'&'.join(params)}"
    return redirect(resolved_target)

class LandingPageView(View):
    def get(self, request):
        utility = Utilities.objects.order_by("-id").first()
        fee = utility.amount if utility else 1.00
        
        event = EventDuration.objects.order_by("-event_id").first()
        now = timezone.now()
        is_open = event and (event.start_date <= now <= event.end_date)
        
        return render(request, 'home/landing.html', {
            'fee': fee,
            'is_open': is_open,
            'utility': utility,
            'event': event,
            'now': now
        })


class RegisterView(View):
    def get(self, request):
        event = EventDuration.objects.order_by("-event_id").first()
        now = timezone.now()
        if not event or now > event.end_date:
            messages.error(request, "The event date has been completed. Registration is no longer available.")
            return redirect('home:landing')
        if not (event and event.start_date <= now <= event.end_date):
            messages.error(request, "The event date has been completed. Registration is no longer available.")
            return redirect('home:landing')

        if request.user.is_authenticated and request.user.statuscode == 1:
            return redirect('home:dashboard')
        form = RegistrationForm()
        return render(request, 'home/register.html', {'form': form})

    def post(self, request):
        event = EventDuration.objects.order_by("-event_id").first()
        now = timezone.now()
        if not event or now > event.end_date:
            messages.error(request, "The event date has been completed. Registration is no longer available.")
            return redirect('home:landing')
        if not (event and event.start_date <= now <= event.end_date):
            messages.error(request, "The event date has been completed. Registration is no longer available.")
            return redirect('home:landing')

        if request.user.is_authenticated and request.user.statuscode == 1:
            return redirect('home:dashboard')
            
        email = request.POST.get('email', '').strip().lower()
        if email:
            existing_user = User.objects.filter(email__iexact=email).first()
            if existing_user:
                if existing_user.statuscode == 1:
                    messages.error(request, f"User already exist with this same {email}")
                    return redirect('home:login')
                else:
                    # User exists but is unpaid/inactive. Check if OTP is verified
                    verification = EmailVerification.objects.filter(email__iexact=email, verified_at__isnull=False).exists()
                    from home.utils import is_testing_mode
                    if is_testing_mode():
                        request.session['registration_user_id'] = str(existing_user.userid)
                    if verification:
                        messages.info(request, "Registration exists but payment is pending. Redirecting to payment.")
                        return custom_redirect('home:payments', existing_user.userid)
                    else:
                        # Re-send verification OTP
                        self._send_new_otp(request, existing_user)
                        messages.info(request, "Verification code sent to email. Please verify OTP.")
                        return custom_redirect('home:verify_otp', existing_user.userid)

        form = RegistrationForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save(commit=False)
                    user.statuscode = 0
                    user.set_password(form.cleaned_data['password'])
                    user.save()
                    
                create_audit_log(request, 'REGISTER', f"User registered: {user.email}", target_user=user)
                from home.utils import is_testing_mode
                if is_testing_mode():
                    request.session['registration_user_id'] = str(user.userid)
                self._send_new_otp(request, user)
                
                messages.success(request, "Registration initiated! Please verify the code sent to your email.")
                return custom_redirect('home:verify_otp', user.userid)
            except Exception as e:
                messages.error(request, f"Registration failed: {str(e)}")
                
        return render(request, 'home/register.html', {'form': form})

    def _send_new_otp(self, request, user):
        # Generate 6-digit verification code
        otp_code = str(random.randint(100000, 999999))
        otp_hash = hashlib.sha256(otp_code.encode()).hexdigest()
        expires_at = timezone.now() + timezone.timedelta(minutes=5)
        
        # Create verification log
        EmailVerification.objects.create(
            email=user.email,
            otp_hash=otp_hash,
            expires_at=expires_at
        )
        
        # Dispatch HTML email
        print(f"[OTP DEBUG] Generated OTP code for {user.email}: {otp_code}")
        EmailService.send_otp_email(user.email, otp_code)


class VerifyOtpView(View):
    def get(self, request):
        token = request.GET.get('reset_token') or request.POST.get('reset_token') or request.GET.get('tab_session_token') or request.POST.get('tab_session_token')
        from home.utils import verify_jwt_token, is_testing_mode
        user_id = verify_jwt_token(token) if token else None
        if not user_id and is_testing_mode():
            user_id = request.session.get('registration_user_id')
        if not user_id:
            messages.error(request, "No registration session active.")
            return redirect('home:register')
        user = User.objects.filter(userid=user_id).first()
        email = user.email if user else ""
        return render(request, 'home/verify_otp.html', {'email': email})

    def post(self, request):
        token = request.GET.get('reset_token') or request.POST.get('reset_token') or request.GET.get('tab_session_token') or request.POST.get('tab_session_token')
        from home.utils import verify_jwt_token, is_testing_mode
        user_id = verify_jwt_token(token) if token else None
        if not user_id and is_testing_mode():
            user_id = request.session.get('registration_user_id')
        if not user_id:
            messages.error(request, "No registration session active.")
            return redirect('home:register')
            
        try:
            user = User.objects.get(userid=user_id)
        except User.DoesNotExist:
            return redirect('home:register')
            
        otp_code = request.POST.get('otp', '').strip()
        if not otp_code:
            messages.error(request, "Please enter verification OTP.")
            return render(request, 'home/verify_otp.html', {'email': user.email})

        verification = EmailVerification.objects.filter(email=user.email, verified_at__isnull=True).order_by('-created_at').first()
        if not verification:
            messages.error(request, "No OTP verification request found. Please request a new code.")
            return render(request, 'home/verify_otp.html', {'email': user.email})

        if timezone.now() > verification.expires_at:
            messages.error(request, "Verification code has expired. Please request a new OTP.")
            return render(request, 'home/verify_otp.html', {'email': user.email})

        if verification.attempt_count >= 5:
            messages.error(request, "Maximum verification attempts exceeded. Please register again.")
            return redirect('home:register')

        # Hash verify checks
        otp_input_hash = hashlib.sha256(otp_code.encode()).hexdigest()
        if otp_input_hash == verification.otp_hash:
            verification.verified_at = timezone.now()
            verification.save()
            
            create_audit_log(request, 'OTP_VERIFIED', f"Email verified: {user.email}", target_user=user)
            purpose = request.GET.get('purpose')
            if purpose == 'forgot_password':
                messages.success(request, "Email verified successfully! Please choose a new password.")
                from django.urls import reverse
                reset_token = request.GET.get('reset_token') or request.POST.get('reset_token')
                return redirect(f"{reverse('home:reset_password')}?reset_token={reset_token}")
            messages.success(request, "Email verified successfully! Please complete registration payment.")
            return custom_redirect('home:payments', user.userid)
        else:
            verification.attempt_count += 1
            verification.save()
            messages.error(request, f"Invalid OTP code. {5 - verification.attempt_count} attempts remaining.")
            return render(request, 'home/verify_otp.html', {'email': user.email})


class LoginView(View):
    def get(self, request):
        event = EventDuration.objects.order_by("-event_id").first()
        now = timezone.now()
        has_not_started = event and (now < event.start_date)
        if not event or has_not_started:
            messages.error(request, "Login is not available at this time.")
            return redirect('home:landing')

        if request.user.is_authenticated:
            return redirect('home:dashboard')
        form = LoginForm()
        return render(request, 'home/login.html', {'form': form})

    def post(self, request):
        event = EventDuration.objects.order_by("-event_id").first()
        now = timezone.now()
        has_not_started = event and (now < event.start_date)
        if not event or has_not_started:
            messages.error(request, "Login is not available at this time.")
            return redirect('home:landing')

        if request.user.is_authenticated:
            return redirect('home:dashboard')
            
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email'].strip()
            password = form.cleaned_data['password']
            
            try:
                user = User.objects.get(email__iexact=email)
                if user.is_staff or user.is_superuser:
                    messages.error(request, "Admin and staff users cannot login here.")
                    return render(request, 'home/login.html', {'form': form})
                if user.check_password(password):
                    # Check payment/verification access matrices
                    if not (user.is_staff or user.is_superuser):
                        # Check if OTP verified
                        verified = EmailVerification.objects.filter(email=user.email, verified_at__isnull=False).exists()
                        if not verified:
                            request.session['registration_user_id'] = str(user.userid)
                            messages.warning(request, "Email verification is pending. Please verify your OTP.")
                            return custom_redirect('home:verify_otp', user.userid)
                            
                        # Check statuscode and successful payment
                        has_success_payment = Payment.objects.filter(user=user, status='SUCCESS').exists()
                        if user.statuscode != 1 or not has_success_payment:
                            request.session['registration_user_id'] = str(user.userid)
                            messages.warning(request, "Please complete your registration payment.")
                            return custom_redirect('home:payments', user.userid)
                                
                    from home.utils import is_testing_mode
                    if is_testing_mode():
                        request.session['registration_user_id'] = str(user.userid)
                        auth_login(request, user, backend='home.backends.EmailAuthBackend')
                    create_audit_log(request, 'LOGIN', f"User logged in: {user.email}")
                    messages.success(request, f"Welcome back, {user.full_name}!")
                    
                    next_url = request.GET.get('next')
                    target_redirect = next_url if next_url else 'home:dashboard'
                    return custom_redirect(target_redirect, user.userid)
                else:
                    messages.error(request, "please enter correct password")
            except User.DoesNotExist:
                messages.error(request, "user is not there please register")
                
        return render(request, 'home/login.html', {'form': form})


class LogoutView(View):
    def get(self, request):
        if request.user.is_authenticated:
            create_audit_log(request, 'LOGOUT', f"User logged out: {request.user.email}")
        auth_logout(request)
        messages.success(request, "You have been logged out.")
        return redirect('home:landing')


class PaymentCheckoutView(View):
    def get(self, request):
        event = EventDuration.objects.order_by("-event_id").first()
        now = timezone.now()
        if not event or now > event.end_date:
            messages.error(request, "The event date has been completed. Registration is no longer available.")
            return redirect('home:landing')

        token = request.GET.get('tab_session_token') or request.POST.get('tab_session_token')
        from home.utils import verify_jwt_token, is_testing_mode
        user_id = verify_jwt_token(token) if token else None
        if not user_id and is_testing_mode():
            user_id = request.session.get('registration_user_id')
        if not user_id:
            if request.user.is_authenticated:
                user = request.user
            else:
                messages.error(request, "Please register first.")
                return redirect('home:register')
        else:
            try:
                user = User.objects.get(userid=user_id)
            except User.DoesNotExist:
                return redirect('home:register')

        has_paid = Payment.objects.filter(user=user, status='SUCCESS').exists()
        if user.statuscode == 1 and has_paid:
            return custom_redirect('home:dashboard', user.userid)

        # Get Dynamic rate from Utilities config
        utility = Utilities.objects.order_by("-id").first()
        fee = utility.amount if utility else 1.00

        try:
            order = PaymentService.create_order(
                amount_in_inr=fee,
                receipt_id=f"rec_{str(user.userid)[:8]}"
            )
            order_id = order['id']
            order_amount = order['amount']
        except Exception as e:
            messages.error(request, f"Checkout initialization failed: {str(e)}")
            return render(request, 'home/payments.html', {
                'user': user,
                'error': str(e),
                'fee_display': fee
            })
        
        from django.conf import settings
        return render(request, 'home/payments.html', {
            'user': user,
            'razorpay_order_id': order_id,
            'amount': order_amount,
            'currency': 'INR',
            'fee_display': fee,
            'RAZORPAY_KEY': settings.RAZORPAY_KEY,
            'is_mock': False  # Sandbox removed!
        })


class PaymentSuccessView(View):
    def post(self, request):
        event = EventDuration.objects.order_by("-event_id").first()
        now = timezone.now()
        if not event or now > event.end_date:
            messages.error(request, "The event date has been completed. Registration is no longer available.")
            return redirect('home:landing')

        razorpay_payment_id = request.POST.get('razorpay_payment_id')
        razorpay_order_id = request.POST.get('razorpay_order_id')
        razorpay_signature = request.POST.get('razorpay_signature')

        if not all([razorpay_payment_id, razorpay_order_id, razorpay_signature]):
            messages.error(request, "Invalid signature callback.")
            return redirect('home:payments')

        try:
            with transaction.atomic():
                is_valid = PaymentService.verify_signature(
                    razorpay_order_id, razorpay_payment_id, razorpay_signature
                )

                if is_valid:
                    # Get user
                    token = request.GET.get('tab_session_token') or request.POST.get('tab_session_token')
                    from home.utils import verify_jwt_token, is_testing_mode
                    user_id = verify_jwt_token(token) if token else None
                    if not user_id and is_testing_mode():
                        user_id = request.session.get('registration_user_id')
                    if user_id:
                        user = User.objects.select_for_update().get(userid=user_id)
                    elif request.user.is_authenticated:
                        user = User.objects.select_for_update().get(userid=request.user.userid)
                    else:
                        messages.error(request, "User session expired.")
                        return redirect('home:register')

                    # Get Dynamic rate from Utilities config
                    utility = Utilities.objects.order_by("-id").first()
                    fee = utility.amount if utility else 1.00

                    # Only create payment entry in database now that payment is successful
                    payment, created = Payment.objects.get_or_create(
                        payment_key=razorpay_payment_id,
                        defaults={
                            'user': user,
                            'paid_amount': fee,
                            'status': 'SUCCESS',
                            'timestamp': timezone.now()
                        }
                    )

                    user.statuscode = 1
                    user.save()

                    from home.utils import is_testing_mode
                    if is_testing_mode():
                        auth_login(request, user, backend='home.backends.EmailAuthBackend')
                    create_audit_log(request, 'PAYMENT_SUCCESS', f"Paid Entry Fee: {fee} INR. Payment ID: {razorpay_payment_id}", target_user=user)
                    
                    # Dispatch success email
                    EmailService.send_payment_success_email(user, payment, order_id=razorpay_order_id)
                    
                    messages.success(request, "Transaction successful! Dashboard workspace unlocked.")
                    return custom_redirect('home:dashboard', user.userid)
                else:
                    messages.error(request, "Payment signature verification failed.")
                    return custom_redirect('home:payments', user_id if user_id else '')
        except Exception as e:
            logger.critical(f"Callback Verification Error: {str(e)}")
            messages.error(request, f"An internal transaction error occurred: {str(e)}")
            return custom_redirect('home:payments', user_id if user_id else '')


class PaymentFailureView(View):
    def get(self, request):
        reason = request.GET.get('reason') or 'The transaction was cancelled or rejected by the credit provider.'
        token = request.GET.get('tab_session_token') or request.POST.get('tab_session_token')
        from home.utils import verify_jwt_token, is_testing_mode
        user_id = verify_jwt_token(token) if token else None
        if not user_id and is_testing_mode():
            user_id = request.session.get('registration_user_id')
        user = None
        if user_id:
            try:
                user = User.objects.get(userid=user_id)
            except User.DoesNotExist:
                pass
        if not user and request.user.is_authenticated:
            user = request.user
            
        return render(request, 'home/payment_failure.html', {
            'reason': reason,
            'user': user
        })

    def post(self, request):
        import urllib.parse
        failure_reason = request.POST.get('failure_reason', 'Transaction Cancelled')
        fail_order_id = request.POST.get('razorpay_order_id', '')
        fail_payment_id = request.POST.get('razorpay_payment_id', '')
        
        token = request.GET.get('tab_session_token') or request.POST.get('tab_session_token')
        from home.utils import verify_jwt_token, is_testing_mode
        user_id = verify_jwt_token(token) if token else None
        if not user_id and is_testing_mode():
            user_id = request.session.get('registration_user_id')
        user = None
        if user_id:
            try:
                user = User.objects.get(userid=user_id)
            except User.DoesNotExist:
                pass
        if not user and request.user.is_authenticated:
            user = request.user

        if user:
            create_audit_log(request, 'PAYMENT_FAILED', f"Payment failed: {failure_reason}", target_user=user)
            utility = Utilities.objects.order_by("-id").first()
            fee = utility.amount if utility else 1.00
            
            import uuid
            Payment.objects.create(
                user=user,
                paid_amount=fee,
                payment_key=fail_payment_id or f"failed_{uuid.uuid4().hex[:8]}",
                status='FAILED'
            )
            EmailService.send_payment_failure_email(user, fail_order_id, fail_payment_id, fee)
            
        return custom_redirect('home:payment_failure', user.userid if user else None, reason=failure_reason)


class DashboardHomeView(View):
    def get(self, request):
        user = request.user
        images = UploadedImage.objects.filter(user=user, status=1)
        recent_logs = AuditLog.objects.filter(actor=user)[:5]
        recent_payments = Payment.objects.filter(user=user)[:5]
        event = EventDuration.objects.order_by("-event_id").first()
        
        return render(request, 'home/dashboard.html', {
            'user': user,
            'images': images,
            'has_uploaded': images.count() >= 1,
            'recent_logs': recent_logs,
            'recent_payments': recent_payments,
            'event': event
        })


class ProfileView(View):
    def get(self, request):
        user = request.user
        images = UploadedImage.objects.filter(user=user, status=1)
        return render(request, 'home/profile.html', {
            'user': user,
            'images': images
        })


class PaymentHistoryView(View):
    def get(self, request):
        user = request.user
        payments = Payment.objects.filter(user=user).order_by('-timestamp')
        return render(request, 'home/payment_history.html', {
            'user': user,
            'payments': payments
        })


class UploadImagesView(View):
    def get(self, request):
        event = EventDuration.objects.order_by("-event_id").first()
        now = timezone.now()
        if not (event and event.start_date <= now <= event.end_date):
            if event and now > event.end_date:
                messages.error(request, "Event is closed, you can't upload")
            else:
                messages.error(request, "Image upload is not available at this time.")
            return redirect('home:dashboard')

        images = UploadedImage.objects.filter(user=request.user, status=1)
        if images.count() >= 1:
            messages.warning(request, "You have already uploaded your audition photographs. Re-upload or editing is not permitted.")
            return redirect('home:dashboard')
            
        utility = Utilities.objects.order_by("-id").first()
        if not utility:
            messages.error(request, "System configuration error: Audition limits not found in database.")
            return redirect('home:dashboard')
            
        min_file_size = utility.min_file_size
        max_file_size = utility.max_file_size

        form = GalleryUploadForm()
        return render(request, 'home/upload.html', {
            'form': form,
            'is_update': False,
            'min_file_size': min_file_size,
            'max_file_size': max_file_size,
        })

    def post(self, request):
        event = EventDuration.objects.order_by("-event_id").first()
        now = timezone.now()
        if not (event and event.start_date <= now <= event.end_date):
            if event and now > event.end_date:
                messages.error(request, "Event is closed, you can't upload")
            else:
                messages.error(request, "Image upload is not available at this time.")
            return redirect('home:dashboard')

        images_count = UploadedImage.objects.filter(user=request.user, status=1).count()
        if images_count >= 1:
            messages.error(request, "Audition photographs have already been submitted and are locked.")
            return redirect('home:dashboard')

        form = GalleryUploadForm(request.POST, request.FILES)
        
        if form.is_valid():
            try:
                img_one = form.cleaned_data['image_one']
                desc_one = form.cleaned_data['description_one']
                img_two = form.cleaned_data.get('image_two')
                desc_two = form.cleaned_data.get('description_two')
                
                # Store images via service
                ImageService.save_gallery_images(
                    user=request.user,
                    image_one=img_one,
                    description_one=desc_one,
                    image_two=img_two,
                    description_two=desc_two
                )
                
                log_msg = "Uploaded two audition photographs." if img_two else "Uploaded one audition photograph."
                create_audit_log(request, 'IMAGE_UPLOAD', log_msg)
                messages.success(request, "you successfully submit images in contest")
                return redirect('home:images')
            except Exception as e:
                messages.error(request, f"Error processing file uploads: {str(e)}")
        else:
            messages.error(request, "Form contains errors. Please check the inputs.")
            
        utility = Utilities.objects.order_by("-id").first()
        if not utility:
            messages.error(request, "System configuration error: Audition limits not found in database.")
            return redirect('home:dashboard')
            
        min_file_size = utility.min_file_size
        max_file_size = utility.max_file_size
        
        return render(request, 'home/upload.html', {
            'form': form, 
            'is_update': images_count >= 1,
            'min_file_size': min_file_size,
            'max_file_size': max_file_size,
        })


class MyGalleryView(View):
    def get(self, request):
        images = UploadedImage.objects.filter(user=request.user, status=1)
        if not images.exists():
            messages.info(request, "You haven't uploaded your audition photos yet.")
            return redirect('home:upload')
            
        # Resolve URLs and get descriptions from the database field
        images_data = []
        for idx, img in enumerate(images):
            desc = img.description if img.description else "Audition Photograph"
            images_data.append({
                'name': img.image_name,
                'url': ImageStorageService.get_image_url(img.image_path),
                'index': idx + 1,
                'description': desc
            })
            
        return render(request, 'home/images.html', {'images': images_data})


class ActivityLogView(View):
    def get(self, request):
        logs = AuditLog.objects.filter(actor=request.user)
        return render(request, 'home/activity.html', {'logs': logs})


def custom_400(request, exception=None):
    return render(request, 'home/errors/400.html', status=400)

def custom_403(request, exception=None):
    return render(request, 'home/errors/403.html', status=403)

def custom_404(request, exception=None):
    from django.contrib.auth import logout as auth_logout
    auth_logout(request)
    return render(request, 'home/errors/404.html', {'is_404': True}, status=404)

def custom_500(request):
    return render(request, 'home/errors/500.html', status=500)


class ForgotPasswordView(View):
    def get(self, request):
        return render(request, 'home/forgot_password.html')

    def post(self, request):
        email = request.POST.get('email', '').strip()
        if not email:
            messages.error(request, "Please enter your email address.")
            return render(request, 'home/forgot_password.html')
            
        user = User.objects.filter(email__iexact=email).first()
        if not user:
            messages.error(request, "user not there please register")
            return render(request, 'home/forgot_password.html')

        import random, hashlib
        from datetime import timedelta
        otp_code = f"{random.randint(100000, 999999)}"
        otp_hash = hashlib.sha256(otp_code.encode()).hexdigest()

        # Clean old ones
        EmailVerification.objects.filter(email=user.email, verified_at__isnull=True).delete()

        # Create new verification entry
        EmailVerification.objects.create(
            email=user.email,
            otp_hash=otp_hash,
            expires_at=timezone.now() + timedelta(minutes=10)
        )

        print(f"[OTP DEBUG] Generated Forgot Password OTP for {user.email}: {otp_code}")
        EmailService.send_password_reset_otp_email(user.email, otp_code)

        from django.urls import reverse
        from home.utils import generate_jwt_token
        reset_token = generate_jwt_token(user.userid)
        return redirect(f"{reverse('home:reset_password')}?reset_token={reset_token}")


class ResetPasswordView(View):
    def get(self, request):
        token = request.GET.get('reset_token')
        from home.utils import verify_jwt_token
        user_id = verify_jwt_token(token) if token else None
        if not user_id:
            messages.error(request, "Session expired or invalid.")
            return redirect('home:login')
        user = User.objects.filter(userid=user_id, is_deleted=False).first()
        if not user:
            messages.error(request, "Session expired or invalid.")
            return redirect('home:login')
        return render(request, 'home/reset_password.html', {'reset_token': token, 'email': user.email})

    def post(self, request):
        token = request.POST.get('reset_token')
        from home.utils import verify_jwt_token
        user_id = verify_jwt_token(token) if token else None
        if not user_id:
            messages.error(request, "Session expired or invalid.")
            return redirect('home:login')

        try:
            user = User.objects.get(userid=user_id)
        except User.DoesNotExist:
            messages.error(request, "User not found.")
            return redirect('home:login')

        otp_code = request.POST.get('otp', '').strip()
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        if not otp_code:
            messages.error(request, "Please enter verification OTP.")
            return render(request, 'home/reset_password.html', {'reset_token': token, 'email': user.email})

        if not password or password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return render(request, 'home/reset_password.html', {'reset_token': token, 'email': user.email})

        # OTP Validation
        from home.models import EmailVerification
        import hashlib
        verification = EmailVerification.objects.filter(email=user.email, verified_at__isnull=True).order_by('-created_at').first()
        if not verification:
            messages.error(request, "No OTP verification request found. Please request a new code.")
            return render(request, 'home/reset_password.html', {'reset_token': token, 'email': user.email})

        if timezone.now() > verification.expires_at:
            messages.error(request, "Verification code has expired. Please request a new OTP.")
            return render(request, 'home/reset_password.html', {'reset_token': token, 'email': user.email})

        if verification.attempt_count >= 5:
            messages.error(request, "Maximum verification attempts exceeded. Please try again.")
            return render(request, 'home/reset_password.html', {'reset_token': token, 'email': user.email})

        otp_input_hash = hashlib.sha256(otp_code.encode()).hexdigest()
        if otp_input_hash != verification.otp_hash:
            verification.attempt_count += 1
            verification.save()
            messages.error(request, f"Invalid OTP code. {5 - verification.attempt_count} attempts remaining.")
            return render(request, 'home/reset_password.html', {'reset_token': token, 'email': user.email})

        # Set OTP verified
        verification.verified_at = timezone.now()
        verification.save()

        # Update Password
        user.set_password(password)
        user.save()

        create_audit_log(request, 'PASSWORD_RESET', f"Password reset for email: {user.email}", target_user=user)
        messages.success(request, "Password reset successfully! Please login with your new password.")
        return redirect('home:login')


class ResendOtpView(View):
    def post(self, request):
        token = request.GET.get('reset_token') or request.POST.get('reset_token') or request.GET.get('tab_session_token') or request.POST.get('tab_session_token')
        from home.utils import verify_jwt_token, is_testing_mode
        user_id = verify_jwt_token(token) if token else None
        if not user_id and is_testing_mode():
            user_id = request.session.get('registration_user_id')

        if not user_id:
            from django.http import JsonResponse
            return JsonResponse({"success": False, "message": "Invalid session."}, status=400)

        try:
            user = User.objects.get(userid=user_id)
        except User.DoesNotExist:
            from django.http import JsonResponse
            return JsonResponse({"success": False, "message": "User not found."}, status=404)

        import random, hashlib
        from datetime import timedelta
        otp_code = f"{random.randint(100000, 999999)}"
        otp_hash = hashlib.sha256(otp_code.encode()).hexdigest()

        # Clean old ones
        EmailVerification.objects.filter(email=user.email, verified_at__isnull=True).delete()

        # Create new one
        EmailVerification.objects.create(
            email=user.email,
            otp_hash=otp_hash,
            expires_at=timezone.now() + timedelta(minutes=10)
        )

        print(f"[OTP DEBUG] Resent OTP code for {user.email}: {otp_code}")
        EmailService.send_otp_email(user.email, otp_code)

        from django.http import JsonResponse
        return JsonResponse({"success": True, "message": "Verification code has been resent to your email address."})
