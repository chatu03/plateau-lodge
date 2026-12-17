from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.views.static import serve
from django.contrib.staticfiles.views import serve as assets
from django.views.generic import RedirectView
from . import views as v

from . import api
from django.views.decorators.http import require_GET

urlpatterns = [
    path("api/revision/", api.version),
    path("api/rooms/", require_GET(v.search)),
    path("api/bookings/", api.bookings),
    path("api/bookings/<uuid:ref>/", api.stay),
    path("api/admin/rooms/", api.configure),
    path("api/admin/rooms/<int:pk>/", api.configure),
    path("api/reports/", require_GET(v.reports)),
    path("api/ready/<int:pk>/", v.ready),
    path("", v.home),
    path("index.html", v.home),
    path("auth.html", v.account),
    path("accounts/login/", RedirectView.as_view(url="/auth.html")),
    path("accounts/", include("django.contrib.auth.urls")),
    path("rooms.html", v.search),
    path("rooms", v.search),
    path("booking.html", v.search),
    path("booking", v.search),
    path("room/<int:pk>/", v.room),
    path("reserve/<int:pk>/", v.reserve),
    path("dashboard/", v.dashboard),
    path("confirmation.html", RedirectView.as_view(url="/dashboard/")),
    path("stay/<uuid:ref>/", v.detail, name="detail"),
    path("ready/<int:pk>/", v.ready),
    path("team/", v.team),
    path("reports/", v.reports),
    path("manage/login/", RedirectView.as_view(url="/auth.html")),
    path("manage/", admin.site.urls),
    re_path(
        r"^(?P<path>(?:css|images|js)/[\w .-]+)$",
        serve,
        {"document_root": settings.BASE},
    ),
    re_path(
        r"^photos/(?P<path>[a-f0-9]+\.webp)$",
        serve,
        {"document_root": settings.MEDIA_ROOT},
    ),
    re_path(r"^static/(?P<path>.*)$", assets, {"insecure": True}),
]
