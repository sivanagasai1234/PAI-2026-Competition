import logging
import zipfile
import csv
from io import BytesIO
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.urls import reverse
from django.db import transaction
from django.utils import timezone
from django.http import HttpResponse
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.core.files.storage import default_storage

from home.models import User, Payment, UploadedImage, Utilities, EventDuration, AuditLog
from home.utils import create_audit_log, parse_client_info
from master.forms import MasterLoginForm, UtilitiesForm, EventDurationForm
from master.decorators import master_admin_required
from django.utils.decorators import method_decorator

logger = logging.getLogger('django')

class MasterLoginView(View):
    def get(self, request):
        if request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser):
            return redirect('master:dashboard')
        form = MasterLoginForm()
        return render(request, 'master/login.html', {'form': form})

    def post(self, request):
        form = MasterLoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username'].strip()
            password = form.cleaned_data['password']

            # Auto-provision temporary master admin if missing
            if username == 'admin@gmail.com' and password == 'admin@123':
                admin_user, created = User.objects.get_or_create(
                    email='admin@gmail.com',
                    defaults={
                        'full_name': 'Master Admin',
                        'phone': '+910000000000',
                        'is_active': True,
                        'is_staff': True,
                        'is_superuser': True,
                        'statuscode': 1
                    }
                )
                if created:
                    admin_user.set_password('admin@123')
                    admin_user.save()
                    logger.info("Master Admin account auto-provisioned.")

            # Authenticate using standard email match since email is unique
            try:
                user = User.objects.get(email=username)
                if user.check_password(password) and (user.is_staff or user.is_superuser):
                    next_url = request.GET.get('next')
                    target_redirect = next_url if next_url else reverse('master:dashboard')
                    from home.utils import is_testing_mode
                    if is_testing_mode():
                        auth_login(request, user, backend='home.backends.EmailAuthBackend')
                        create_audit_log(request, 'ADMIN_LOGIN', f"Admin logged in: {user.email}")
                        messages.success(request, "Welcome to the Master Dashboard.")
                        return redirect(target_redirect)
                        
                    create_audit_log(request, 'ADMIN_LOGIN', f"Admin logged in: {user.email}")
                    messages.success(request, "Welcome to the Master Dashboard.")
                    
                    from home.utils import generate_jwt_token
                    token = generate_jwt_token(user.userid)
                    separator = '&' if '?' in target_redirect else '?'
                    return redirect(f"{target_redirect}{separator}tab_session_token={token}")
                else:
                    messages.error(request, "Invalid master-admin credentials.")
            except User.DoesNotExist:
                messages.error(request, "Invalid master-admin credentials.")

        return render(request, 'master/login.html', {'form': form})


class MasterLogoutView(View):
    def get(self, request):
        if request.user.is_authenticated:
            create_audit_log(request, 'ADMIN_LOGOUT', f"Admin logged out: {request.user.email}")
        auth_logout(request)
        messages.success(request, "Logged out successfully.")
        return redirect('master:login')


@method_decorator(master_admin_required, name='dispatch')
class MasterDashboardView(View):
    def get(self, request):
        today = timezone.now().date()

        # Stats counters
        total_users = User.objects.filter(is_deleted=False, is_staff=False, is_superuser=False).count()
        active_users = User.objects.filter(statuscode=1, is_deleted=False, is_staff=False, is_superuser=False).count()
        inactive_users = User.objects.filter(statuscode=0, is_deleted=False, is_staff=False, is_superuser=False).count()
        deleted_users = User.objects.filter(is_deleted=True, is_staff=False, is_superuser=False).count()

        total_images = UploadedImage.objects.count()
        images_today = UploadedImage.objects.filter(created_at__date=today).count()

        payments_qs = Payment.objects.filter(status='SUCCESS')
        total_payments = payments_qs.aggregate(total=Sum('paid_amount'))['total'] or 0.00
        payments_today_qs = payments_qs.filter(timestamp__date=today)
        payments_today = payments_today_qs.aggregate(total=Sum('paid_amount'))['total'] or 0.00

        user_activities_today = AuditLog.objects.filter(actor_type='USER', timestamp__date=today).count()
        admin_activities_today = AuditLog.objects.filter(actor_type='ADMIN', timestamp__date=today).count()

        # Registrations Search & Pagination
        r_search = request.GET.get('r_search', '').strip()
        regs_qs = User.objects.filter(is_deleted=False, is_staff=False, is_superuser=False).order_by('-created_at')
        if r_search:
            regs_qs = regs_qs.filter(
                Q(full_name__icontains=r_search) |
                Q(email__icontains=r_search) |
                Q(phone__icontains=r_search)
            )
        r_paginator = Paginator(regs_qs, 5)
        r_page = request.GET.get('r_page', 1)
        r_page_obj = r_paginator.get_page(r_page)

        # Payments Search & Pagination
        p_search = request.GET.get('p_search', '').strip()
        payments_list_qs = Payment.objects.all().order_by('-timestamp')
        if p_search:
            payments_list_qs = payments_list_qs.filter(
                Q(user__full_name__icontains=p_search) |
                Q(user__email__icontains=p_search) |
                Q(payment_key__icontains=p_search) |
                Q(status__icontains=p_search)
            )
        p_paginator = Paginator(payments_list_qs, 5)
        p_page = request.GET.get('p_page', 1)
        p_page_obj = p_paginator.get_page(p_page)

        return render(request, 'master/dashboard.html', {
            'total_users': total_users,
            'active_users': active_users,
            'inactive_users': inactive_users,
            'deleted_users': deleted_users,
            'total_images': total_images,
            'images_today': images_today,
            'total_payments': total_payments,
            'payments_today': payments_today,
            'user_activities_today': user_activities_today,
            'admin_activities_today': admin_activities_today,
            
            'r_search': r_search,
            'r_page_obj': r_page_obj,
            'p_search': p_search,
            'p_page_obj': p_page_obj,
        })


@method_decorator(master_admin_required, name='dispatch')
class UserListView(View):
    def get(self, request):
        users_qs = User.objects.all()

        # 1. Search Query
        q_search = request.GET.get('search', '').strip()
        if q_search:
            users_qs = users_qs.filter(
                Q(full_name__icontains=q_search) |
                Q(email__icontains=q_search) |
                Q(phone__icontains=q_search) |
                Q(userid__icontains=q_search)
            )

        # 2. Status Filters
        q_status = request.GET.get('status', 'all').strip().lower()
        if q_status == 'active':
            users_qs = users_qs.filter(statuscode=1, is_deleted=False)
        elif q_status == 'inactive':
            users_qs = users_qs.filter(statuscode=0, is_deleted=False)
        elif q_status == 'deleted':
            users_qs = users_qs.filter(is_deleted=True)
        else:
            users_qs = users_qs.filter(is_deleted=False)

        # 3. Date Range Filters
        q_date = request.GET.get('date', '').strip()
        now = timezone.now()
        if q_date == 'today':
            users_qs = users_qs.filter(created_at__date=now.date())
        elif q_date == '7days':
            users_qs = users_qs.filter(created_at__gte=now - timezone.timedelta(days=7))
        elif q_date == '30days':
            users_qs = users_qs.filter(created_at__gte=now - timezone.timedelta(days=30))

        # 4. Activity Filter
        q_activity = request.GET.get('activity', '').strip()
        if q_activity == 'active_users':
            users_qs = users_qs.filter(last_login__gte=now - timezone.timedelta(days=3))
        elif q_activity == 'inactive_users':
            users_qs = users_qs.filter(Q(last_login__isnull=True) | Q(last_login__lt=now - timezone.timedelta(days=30)))

        # 5. Sorting
        q_sort = request.GET.get('sort', '-created_at').strip()
        users_qs = users_qs.order_by(q_sort)

        # 6. Pagination
        per_page_param = request.GET.get('per_page', '20').strip()
        if per_page_param.lower() == 'all':
            per_page = users_qs.count() or 1
        else:
            try:
                per_page = int(per_page_param)
            except ValueError:
                per_page = 20

        paginator = Paginator(users_qs, per_page)
        page_number = request.GET.get('page', 1)
        page_obj = paginator.get_page(page_number)

        # Capture search logs
        create_audit_log(request, 'USER_SEARCH', f"Searched users. Found {users_qs.count()} entries.")

        all_users = User.objects.filter(is_deleted=False).order_by('full_name')

        return render(request, 'master/users.html', {
            'page_obj': page_obj,
            'search': q_search,
            'status': q_status,
            'date': q_date,
            'activity': q_activity,
            'sort': q_sort,
            'per_page': per_page,
            'per_page_param': per_page_param,
            'all_users': all_users
        })


@method_decorator(master_admin_required, name='dispatch')
class BulkUserActionView(View):
    def post(self, request):
        action = request.POST.get('action')
        user_ids = request.POST.getlist('user_ids')

        if not action or not user_ids:
            messages.warning(request, "No users or actions specified.")
            return redirect('master:users')

        try:
            with transaction.atomic():
                users = User.objects.filter(userid__in=user_ids)
                count = users.count()

                if action == 'activate':
                    users.update(statuscode=1, is_deleted=False)
                    for user in users:
                        create_audit_log(request, 'USER_ACTIVATE', f"Activated user: {user.email}", target_user=user)
                    messages.success(request, f"Activated {count} users successfully.")
                elif action == 'deactivate':
                    users = users.exclude(userid=request.user.userid).exclude(is_staff=True).exclude(is_superuser=True)
                    users.update(statuscode=0)
                    for user in users:
                        create_audit_log(request, 'USER_DEACTIVATE', f"Deactivated user: {user.email}", target_user=user)
                    messages.success(request, f"Deactivated {users.count()} users.")
                elif action == 'delete':
                    users = users.exclude(userid=request.user.userid).exclude(is_staff=True).exclude(is_superuser=True)
                    users.update(is_deleted=True, statuscode=0)
                    for user in users:
                        create_audit_log(request, 'USER_DELETE', f"Soft-deleted user: {user.email}", target_user=user)
                    messages.success(request, f"Soft-deleted {users.count()} users.")
        except Exception as e:
            messages.error(request, f"Bulk action failed: {str(e)}")

        return redirect('master:users')


@method_decorator(master_admin_required, name='dispatch')
class UserDetailView(View):
    def get(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        images = user.uploaded_images.filter(status=1)
        payments = user.payments.all()
        activities = AuditLog.objects.filter(actor=user)

        total_payments = payments.filter(status='SUCCESS').aggregate(total=Sum('paid_amount'))['total'] or 0.00
        account_age = (timezone.now() - user.created_at).days

        create_audit_log(request, 'USER_VIEW', f"Viewed user profile detail: {user.email}", target_user=user)

        all_users = User.objects.filter(is_deleted=False).order_by('full_name')

        return render(request, 'master/user_detail.html', {
            'target_user': user,
            'images': images,
            'payments': payments,
            'activities': activities,
            'total_payments': total_payments,
            'account_age': account_age,
            'all_users': all_users
        })


@method_decorator(master_admin_required, name='dispatch')
class UserActivateView(View):
    def get(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        user.statuscode = 1
        user.is_deleted = False
        user.save()
        create_audit_log(request, 'USER_ACTIVATE', f"Activated account: {user.email}", target_user=user)
        messages.success(request, f"User {user.full_name} activated successfully.")
        return redirect('master:user_detail', pk=pk)


@method_decorator(master_admin_required, name='dispatch')
class UserDeactivateView(View):
    def get(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        if user.userid == request.user.userid:
            messages.error(request, "You cannot deactivate your own account.")
            return redirect('master:user_detail', pk=pk)
        if user.is_staff or user.is_superuser:
            messages.error(request, "You cannot deactivate an administrator account.")
            return redirect('master:user_detail', pk=pk)
        user.statuscode = 0
        user.save()
        create_audit_log(request, 'USER_DEACTIVATE', f"Deactivated account: {user.email}", target_user=user)
        messages.success(request, f"User {user.full_name} deactivated.")
        return redirect('master:user_detail', pk=pk)


@method_decorator(master_admin_required, name='dispatch')
class UserDeleteView(View):
    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        if user.userid == request.user.userid:
            messages.error(request, "You cannot delete your own account.")
            return redirect('master:user_detail', pk=pk)
        if user.is_staff or user.is_superuser:
            messages.error(request, "You cannot delete an administrator account.")
            return redirect('master:user_detail', pk=pk)
        
        reason = request.POST.get('reason', 'Administrative decision')
        user.is_deleted = True
        user.statuscode = 0
        user.save()
        
        create_audit_log(request, 'USER_DELETE', f"Soft-deleted user: {user.email}. Reason: {reason}", target_user=user)
        messages.success(request, f"User {user.full_name} soft-deleted.")
        return redirect('master:users')


@method_decorator(master_admin_required, name='dispatch')
class DownloadUserImagesView(View):
    def get(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        images = user.uploaded_images.filter(status=1)
        if not images.exists():
            messages.error(request, "This user has not uploaded any images.")
            return redirect('master:user_detail', pk=pk)

        zip_buffer = BytesIO()
        dt_str = timezone.now().strftime('%Y%m%d_%H%M%S')
        folder_name = f"npc_{dt_str}"
        with zipfile.ZipFile(zip_buffer, 'w') as zf:
            for img in images:
                try:
                    with default_storage.open(img.image_path, 'rb') as f:
                        zf.writestr(f"{folder_name}/{img.image_name}", f.read())
                except Exception:
                    pass

        zip_buffer.seek(0)
        response = HttpResponse(zip_buffer.read(), content_type='application/zip')
        response['Content-Disposition'] = f'attachment; filename=audition_photos_{user.userid}.zip'
        
        create_audit_log(request, 'IMAGE_DOWNLOAD', f"Downloaded all images zip for user: {user.email}", target_user=user)
        return response


@method_decorator(master_admin_required, name='dispatch')
class DownloadCenterView(View):
    def get(self, request):
        return render(request, 'master/downloads.html')

    def post(self, request):
        export_type = request.POST.get('export_type', 'csv')
        status = request.POST.get('status', 'all')
        
        users = User.objects.all()
        if status == 'active':
            users = users.filter(statuscode=1, is_deleted=False)
        elif status == 'inactive':
            users = users.filter(statuscode=0, is_deleted=False)
        elif status == 'deleted':
            users = users.filter(is_deleted=True)
        else:
            users = users.filter(is_deleted=False)

        if export_type == 'csv':
            response = HttpResponse(content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename=participants_{status}_{timezone.now().date()}.csv'
            
            writer = csv.writer(response)
            writer.writerow(['PID', 'Full Name', 'Email', 'Phone', 'Address', 'State', 'City', 'Status', 'Paid Amount', 'Created At'])
            for u in users:
                paid_amount = u.payments.filter(status='SUCCESS').first().paid_amount if u.payments.filter(status='SUCCESS').exists() else 0.00
                status_display = "Active" if u.statuscode == 1 else "Inactive"
                writer.writerow([u.pid, u.full_name, u.email, u.phone, u.address, u.state, u.city, status_display, paid_amount, u.created_at])
                
            create_audit_log(request, 'EXPORT', f"Exported participants CSV file for status: {status}")
            return response
            
        elif export_type == 'zip':
            zip_buffer = BytesIO()
            dt_str = timezone.now().strftime('%Y%m%d_%H%M%S')
            folder_name = f"npc_{dt_str}"
            with zipfile.ZipFile(zip_buffer, 'w') as zf:
                for u in users:
                    images = u.uploaded_images.filter(status=1)
                    for img in images:
                        try:
                            with default_storage.open(img.image_path, 'rb') as f:
                                zf.writestr(f"{folder_name}/{img.image_name}", f.read())
                        except Exception:
                            pass
            
            zip_buffer.seek(0)
            response = HttpResponse(zip_buffer.read(), content_type='application/zip')
            response['Content-Disposition'] = f'attachment; filename=gallery_bundle_{status}_{timezone.now().date()}.zip'
            
            create_audit_log(request, 'EXPORT', f"Exported participants ZIP bundle for status: {status}")
            return response
            
        return redirect('master:downloads')


@method_decorator(master_admin_required, name='dispatch')
class PaymentListView(View):
    def get(self, request):
        payments_qs = Payment.objects.all().select_related('user')

        # Filters
        q_search = request.GET.get('search', '').strip()
        if q_search:
            payments_qs = payments_qs.filter(
                Q(user__full_name__icontains=q_search) |
                Q(user__email__icontains=q_search) |
                Q(payment_key__icontains=q_search)
            )

        q_status = request.GET.get('status', '').strip()
        if q_status:
            payments_qs = payments_qs.filter(status=q_status)

        # Pagination
        paginator = Paginator(payments_qs, 10)
        page_number = request.GET.get('page', 1)
        page_obj = paginator.get_page(page_number)

        create_audit_log(request, 'PAYMENT_VIEW', "Viewed payments list.")

        return render(request, 'master/payments.html', {
            'page_obj': page_obj,
            'search': q_search,
            'status': q_status
        })


@method_decorator(master_admin_required, name='dispatch')
class PaymentRateListView(View):
    def get(self, request):
        rates = Utilities.objects.all().order_by('-id')
        events = EventDuration.objects.all().order_by('-event_id')
        create_audit_log(request, 'UTILITY_VIEW', "Viewed audition utilities and event schedules.")
        return render(request, 'master/payment_rates.html', {
            'rates': rates,
            'events': events
        })


@method_decorator(master_admin_required, name='dispatch')
class PaymentRateEditView(View):
    def get(self, request, pk):
        rate = get_object_or_404(Utilities, pk=pk)
        form = UtilitiesForm(instance=rate)
        return render(request, 'master/payment_rate_edit.html', {
            'form': form,
            'rate': rate,
            'is_event': False
        })

    def post(self, request, pk):
        rate_obj = get_object_or_404(Utilities, pk=pk)
        form = UtilitiesForm(request.POST, instance=rate_obj)
        
        if form.is_valid():
            reason = form.cleaned_data['reason']
            
            old_amount = rate_obj.amount
            old_min_f = rate_obj.min_file_size
            old_max_f = rate_obj.max_file_size

            with transaction.atomic():
                form.save()
                
                log_msg = (
                    f"Modified Utilities config {rate_obj.id}: "
                    f"Amount {old_amount}->{rate_obj.amount}, "
                    f"Files {old_min_f}->{rate_obj.min_file_size} MB to {old_max_f}->{rate_obj.max_file_size} MB. "
                    f"Reason: {reason}"
                )
                create_audit_log(request, 'UTILITY_UPDATE', log_msg)
                messages.success(request, "Utilities configuration adjusted successfully.")
                return redirect('master:payment_rates')
        else:
            messages.error(request, "Failed to save configuration. Please check values.")
            
        return render(request, 'master/payment_rate_edit.html', {
            'form': form,
            'rate': rate_obj,
            'is_event': False
        })


@method_decorator(master_admin_required, name='dispatch')
class EventDurationEditView(View):
    def get(self, request, pk):
        event = get_object_or_404(EventDuration, pk=pk)
        form = EventDurationForm(instance=event)
        return render(request, 'master/payment_rate_edit.html', {
            'form': form,
            'rate': event,
            'is_event': True
        })

    def post(self, request, pk):
        event_obj = get_object_or_404(EventDuration, pk=pk)
        form = EventDurationForm(request.POST, instance=event_obj)
        
        if form.is_valid():
            reason = form.cleaned_data['reason']
            
            old_start = event_obj.start_date
            old_end = event_obj.end_date

            with transaction.atomic():
                form.save()
                
                log_msg = (
                    f"Modified EventDuration config {event_obj.event_id}: "
                    f"Dates [{old_start} to {old_end}] -> [{event_obj.start_date} to {event_obj.end_date}]. "
                    f"Reason: {reason}"
                )
                create_audit_log(request, 'UTILITY_UPDATE', log_msg)
                messages.success(request, "Event duration schedule adjusted successfully.")
                return redirect('master:payment_rates')
        else:
            messages.error(request, "Failed to save configuration. Please check values.")
            
        return render(request, 'master/payment_rate_edit.html', {
            'form': form,
            'rate': event_obj,
            'is_event': True
        })


@method_decorator(master_admin_required, name='dispatch')
class PaymentRateHistoryListView(View):
    def get(self, request):
        history_qs = AuditLog.objects.filter(action='UTILITY_UPDATE')
        
        paginator = Paginator(history_qs, 20)
        page_number = request.GET.get('page', 1)
        page_obj = paginator.get_page(page_number)
        
        create_audit_log(request, 'UTILITY_HISTORY_VIEW', "Viewed utility configuration change logs.")
        return render(request, 'master/payment_rate_history.html', {'page_obj': page_obj})


@method_decorator(master_admin_required, name='dispatch')
class AuditLogListView(View):
    def get(self, request):
        logs_qs = AuditLog.objects.filter(actor_type='USER').select_related('actor')

        # Filters
        q_search = request.GET.get('search', '').strip()
        if q_search:
            logs_qs = logs_qs.filter(
                Q(actor_username__icontains=q_search) |
                Q(action__icontains=q_search) |
                Q(description__icontains=q_search) |
                Q(ip_address__icontains=q_search)
            )

        # Pagination
        paginator = Paginator(logs_qs, 50)
        page_number = request.GET.get('page', 1)
        page_obj = paginator.get_page(page_number)

        return render(request, 'master/logs.html', {
            'page_obj': page_obj,
            'search': q_search
        })


@method_decorator(master_admin_required, name='dispatch')
class AdminLogListView(View):
    def get(self, request):
        logs_qs = AuditLog.objects.filter(actor_type='ADMIN').select_related('actor')

        # Filters
        q_search = request.GET.get('search', '').strip()
        if q_search:
            logs_qs = logs_qs.filter(
                Q(actor_username__icontains=q_search) |
                Q(action__icontains=q_search) |
                Q(description__icontains=q_search) |
                Q(ip_address__icontains=q_search)
            )

        # Pagination
        paginator = Paginator(logs_qs, 50)
        page_number = request.GET.get('page', 1)
        page_obj = paginator.get_page(page_number)

        return render(request, 'master/admin_logs.html', {
            'page_obj': page_obj,
            'search': q_search
        })
