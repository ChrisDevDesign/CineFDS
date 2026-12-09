from .models import Cart


def cinefds_context(request):
    cart_count = 0
    if request.user.is_authenticated:
        cart = (
            Cart.objects.filter(user=request.user, is_paid=False)
            .prefetch_related('cart_items')
            .first()
        )
        if cart:
            cart_count = sum(item.quantity for item in cart.cart_items.all())
    return {
        'cart_count': cart_count,
    }
