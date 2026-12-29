from django.contrib import admin

from .models import StatusChange, Ticket


class StatusChangeInline(admin.TabularInline):
    model = StatusChange
    extra = 0
    can_delete = False
    readonly_fields = ["status", "comment", "changed_by", "changed_at"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "room", "category", "status", "photo_state", "created_at"]
    list_filter = ["status", "category", "photo_state"]
    search_fields = ["title", "room"]
    # Statusul se schimbă doar din aplicație, ca să rămână în istoric.
    readonly_fields = ["author", "status", "photo_blob", "thumbnail_blob", "photo_state"]
    inlines = [StatusChangeInline]

    def has_add_permission(self, request):
        return False
