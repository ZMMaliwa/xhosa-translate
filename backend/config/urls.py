from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import TemplateView
from rest_framework.routers import DefaultRouter

from translator import views

router = DefaultRouter()
router.register("glossary", views.GlossaryViewSet, basename="glossary")
router.register("history", views.HistoryViewSet, basename="history")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/translate/", views.translate, name="translate"),
    path("api/health/", views.health, name="health"),
    path("api/", include(router.urls)),
    # Everything else is the React app (built into frontend/dist/index.html).
    re_path(r"^(?!api/|admin/|static/).*$", TemplateView.as_view(template_name="index.html")),
]
