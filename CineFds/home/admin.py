from django.contrib import admin
from .models import (
    AuditLog,
    Cart,
    CartFoodItem,
    CartItems,
    Comida,
    Coupon,
    Movie,
    MovieCategory,
    Order,
    Rating,
    Room,
    SeatHold,
    SeatReservation,
    Session,
)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'actor_username', 'action', 'entity_type', 'entity_label', 'ip_address')
    list_filter = ('action', 'entity_type')
    search_fields = ('actor_username', 'entity_id', 'entity_label')
    readonly_fields = (
        'uid',
        'actor',
        'actor_username',
        'action',
        'entity_type',
        'entity_id',
        'entity_label',
        'changes',
        'ip_address',
        'created_at',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(MovieCategory)
admin.site.register(Movie)
admin.site.register(Room)
admin.site.register(Session)
admin.site.register(SeatHold)
admin.site.register(Comida)
admin.site.register(Coupon)
admin.site.register(Cart)
admin.site.register(CartItems)
admin.site.register(CartFoodItem)
admin.site.register(Rating)
admin.site.register(Order)
admin.site.register(SeatReservation)
