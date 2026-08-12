from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView



urlpatterns = [
    path('admin/', admin.site.urls),
    path('master', RedirectView.as_view(url='/master/login/', permanent=False, query_string=True)),
    path('master/', include('master.urls', namespace='master')),
    path('user/', include('home.urls', namespace='home')),
    path('', RedirectView.as_view(url='/user/', permanent=False)),
]

# Serve media and static files (supporting production serving and optional subpath prefix)
from django.contrib.staticfiles.views import serve as staticfiles_serve
from django.views.static import serve as media_serve
from django.urls import re_path

def custom_media_serve(request, path, document_root=None, **kwargs):
    import os
    # Try the main MEDIA_ROOT first
    if document_root:
        full_path = os.path.join(document_root, path)
        if os.path.exists(full_path):
            return media_serve(request, path, document_root=document_root, **kwargs)
    # Fallback to local project media folder
    local_media_root = os.path.join(settings.BASE_DIR, 'media')
    local_full_path = os.path.join(local_media_root, path)
    if os.path.exists(local_full_path):
        return media_serve(request, path, document_root=local_media_root, **kwargs)
    # Default to regular serve (which will raise a clean 404)
    return media_serve(request, path, document_root=document_root, **kwargs)

urlpatterns += [
    re_path(r'^(?:npc/)?static/(?P<path>.*)$', staticfiles_serve, {'insecure': True}),
    re_path(r'^(?:npc/)?media/(?P<path>.*)$', custom_media_serve, {'document_root': settings.MEDIA_ROOT}),
]

# Custom error views
handler400 = 'home.views.custom_400'
handler403 = 'home.views.custom_403'
handler404 = 'home.views.custom_404'
handler500 = 'home.views.custom_500'

# Catch-all pattern for custom 404 page in development
from home.views import custom_404
from django.urls import re_path
urlpatterns += [
    re_path(r'^.*$', custom_404, name='catch_all_404'),
]

