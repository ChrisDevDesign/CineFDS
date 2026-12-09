from django.contrib import admin
from .models import (
    MovieCategory,
    Movie,
    Cart,
    CartItems,
    CartFoodItem,
    Comida,
    Rating,
    Order,
    SeatReservation,
)

admin.site.register(MovieCategory)
admin.site.register(Movie)
admin.site.register(Comida)
admin.site.register(Cart)
admin.site.register(CartItems)
admin.site.register(CartFoodItem)
admin.site.register(Rating)
admin.site.register(Order)
admin.site.register(SeatReservation)
