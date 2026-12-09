from decimal import Decimal
import uuid
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


class BaseModel(models.Model):
    uid = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True)
    created_at = models.DateField(auto_now_add=True)
    updated_at = models.DateField(auto_now=True)

    class Meta:
        abstract = True


class MovieCategory(BaseModel):
    category_name = models.CharField(max_length=100)

    class Meta:
        ordering = ['category_name']
        verbose_name = 'Gênero'
        verbose_name_plural = 'Gêneros'

    def __str__(self):
        return self.category_name


class Movie(BaseModel):
    category = models.ForeignKey(
        MovieCategory, on_delete=models.CASCADE, related_name='movies'
    )
    movie_name = models.CharField(max_length=100)
    price = models.IntegerField(default=32, validators=[MinValueValidator(1)])
    images = models.CharField(max_length=500)
    rating = models.IntegerField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(5)]
    )
    sinopse = models.TextField(max_length=1000, blank=True)
    duration_minutes = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    horario1 = models.TimeField(null=True, blank=True)
    horario2 = models.TimeField(null=True, blank=True)
    horario3 = models.TimeField(null=True, blank=True)
    horario4 = models.TimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at', 'movie_name']
        verbose_name = 'Filme'
        verbose_name_plural = 'Filmes'

    @property
    def get_duration_display(self):
        if not self.duration_minutes:
            return 'Duração não informada'
        hours = self.duration_minutes // 60
        minutes = self.duration_minutes % 60
        if hours and minutes:
            return f'{hours}h {minutes:02d}min'
        if hours:
            return f'{hours}h'
        return f'{minutes}min'

    @property
    def showtimes(self):
        slots = [self.horario1, self.horario2, self.horario3, self.horario4]
        return [slot.strftime('%H:%M') for slot in slots if slot is not None]

    @property
    def half_price(self):
        return (Decimal(self.price) * Decimal('0.5')).quantize(Decimal('0.01'))

    def __str__(self):
        return self.movie_name


class Comida(models.Model):
    nome = models.CharField(max_length=100)
    preco = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    imagem = models.ImageField(upload_to='comidas/', blank=True, null=True)

    class Meta:
        ordering = ['nome']
        verbose_name = 'Item da Bomboniere'
        verbose_name_plural = 'Itens da Bomboniere'

    def __str__(self):
        return self.nome


class Cart(BaseModel):
    user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='cart'
    )
    is_paid = models.BooleanField(default=False)

    @property
    def total_tickets(self):
        return sum(item.quantity for item in self.cart_items.all())

    @property
    def tickets_subtotal(self):
        total = Decimal('0.00')
        for item in self.cart_items.select_related('movie').all():
            total += item.subtotal
        return total.quantize(Decimal('0.01'))

    @property
    def foods_subtotal(self):
        total = Decimal('0.00')
        for item in self.food_items.select_related('comida').all():
            total += item.subtotal
        return total.quantize(Decimal('0.01'))

    @property
    def total_price(self):
        return (self.tickets_subtotal + self.foods_subtotal).quantize(Decimal('0.01'))


class CartItems(BaseModel):
    TICKET_INTEIRA = 'inteira'
    TICKET_MEIA = 'meia'
    TICKET_TYPE_CHOICES = [
        (TICKET_INTEIRA, 'Inteira'),
        (TICKET_MEIA, 'Meia-entrada'),
    ]

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='cart_items')
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE)
    ticket_type = models.CharField(
        max_length=10, choices=TICKET_TYPE_CHOICES, default=TICKET_INTEIRA
    )
    quantity = models.PositiveIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(10)]
    )
    showtime = models.CharField(max_length=10, blank=True, default='')

    @property
    def unit_price(self):
        base = Decimal(self.movie.price)
        if self.ticket_type == self.TICKET_MEIA:
            return (base * Decimal('0.5')).quantize(Decimal('0.01'))
        return base.quantize(Decimal('0.01'))

    @property
    def subtotal(self):
        return (self.unit_price * self.quantity).quantize(Decimal('0.01'))


class CartFoodItem(BaseModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='food_items')
    comida = models.ForeignKey(Comida, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(20)]
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['cart', 'comida'], name='unique_cart_comida'
            )
        ]

    @property
    def subtotal(self):
        return (self.comida.preco * self.quantity).quantize(Decimal('0.01'))


class Rating(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='ratings')
    score = models.FloatField(choices=[(i, i) for i in range(6)], default=0)


class Order(BaseModel):
    PAYMENT_CHOICES = [
        ('pix', 'Pix'),
        ('cartao', 'Cartão de crédito'),
        ('boleto', 'Boleto bancário'),
    ]

    code = models.CharField(max_length=16, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    movie = models.ForeignKey(Movie, on_delete=models.SET_NULL, null=True, blank=True)
    movie_name_snapshot = models.CharField(max_length=120)
    showtime = models.CharField(max_length=10, blank=True, default='')
    seats_summary = models.CharField(max_length=255, blank=True, default='')
    tickets_summary = models.TextField(blank=True, default='')
    foods_summary = models.TextField(blank=True, default='')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES)
    payer_name = models.CharField(max_length=120)
    payer_document = models.CharField(max_length=20, blank=True, default='')
    total_amount = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        ordering = ['-created_at', '-uid']

    def __str__(self):
        return f'{self.code} — {self.movie_name_snapshot}'


class SeatReservation(BaseModel):
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name='seat_reservations'
    )
    movie = models.ForeignKey(
        Movie, on_delete=models.CASCADE, related_name='seat_reservations'
    )
    showtime = models.CharField(max_length=10, default='Padrão')
    seat_code = models.CharField(max_length=10)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['movie', 'showtime', 'seat_code'],
                name='unique_movie_showtime_seat',
            )
        ]

    def __str__(self):
        return f'{self.movie.movie_name} ({self.showtime}) — {self.seat_code}'
