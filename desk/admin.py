from django.contrib import admin
from .models import Room, Photo, Lodge, Event

admin.site.site_header = "Petauke Plateau · Management"
admin.site.site_url = "/dashboard/"


class Gallery(admin.TabularInline):
    model = Photo
    extra = 1


class Config(admin.ModelAdmin):
    def has_module_permission(self, r):
        return r.user.is_superuser

    def has_delete_permission(self, r, obj=None):
        return False

    def save_model(self, r, obj, form, change):
        super().save_model(r, obj, form, change)
        Event.objects.create(
            actor=r.user,
            action=f"{obj} · " + ", ".join(form.changed_data or ["gallery"]),
        )


@admin.register(Room)
class Rooms(Config):
    list_display = ["number", "name", "kind", "capacity", "rate", "active", "ready"]
    readonly_fields = ["ready"]
    inlines = [Gallery]


@admin.register(Lodge)
class Settings(Config):
    def has_add_permission(self, r):
        return not Lodge.objects.exists()
