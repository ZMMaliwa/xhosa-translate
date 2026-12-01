from django.contrib import admin

from . import services
from .models import GlossaryTerm, Translation


@admin.register(GlossaryTerm)
class GlossaryTermAdmin(admin.ModelAdmin):
    list_display = ("xhosa", "english", "part_of_speech", "domain")
    list_filter = ("domain",)
    search_fields = ("xhosa", "english")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        services.invalidate_index()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        services.invalidate_index()


@admin.register(Translation)
class TranslationAdmin(admin.ModelAdmin):
    list_display = ("direction", "source_text", "mode", "created_at")
    list_filter = ("direction", "mode")
