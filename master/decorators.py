from functools import wraps
from django.shortcuts import redirect
from django.urls import reverse
from django.contrib import messages

def master_admin_required(view_func):
    """
    Decorator for views that checks that the user is logged in and is a staff member
    or superuser, redirecting to the master login page if not.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, "Please log in with master-admin credentials.")
            return redirect(f"{reverse('master:login')}?next={request.path}")
            
        if not (request.user.is_staff or request.user.is_superuser):
            messages.error(request, "Access denied. Master-admin privileges required.")
            return redirect(reverse('master:login'))
            
        return view_func(request, *args, **kwargs)
    return _wrapped_view
