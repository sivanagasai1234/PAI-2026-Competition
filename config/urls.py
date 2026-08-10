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

# Serve media and static files in development
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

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

