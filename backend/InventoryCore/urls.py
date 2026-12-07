from django.contrib import admin
from django.urls import path, include
from django.conf.urls.static import static
from django.conf import settings

admin.site.site_header = "Inventory Management Admin Portal"
admin.site.site_title = "Inventory"
admin.site.index_title = "Welcome"

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/inventory/', include('inventory.urls')),
    path('api/auth/', include('authentication.urls')),
    path('api/user/', include('user_manager.urls')),
    path('api/restaurant/', include('restaurant.urls')),
    path('api/schedule/', include('schedule.urls')),
    path('api/order/', include('order.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)