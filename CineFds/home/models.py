from decimal import Decimal
import secrets
import uuid

from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.templatetags.static import static
from django.utils import timezone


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
    # Campos legados mantidos como espelho de compatibilidade (sincronizados com Session)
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
    def legacy_showtimes(self):
        slots = [self.horario1, self.horario2, self.horario3, self.horario4]
        return [slot.strftime('%H:%M') for slot in slots if slot is not None]

    @property
    def showtimes(self):
        prefetched = getattr(self, '_prefetched_objects_cache', {})
        if 'sessions' in prefetched:
            active_sessions = [s for s in prefetched['sessions'] if s.is_active]
        elif self.pk:
            active_sessions = list(
                self.sessions.filter(is_active=True).order_by('session_date', 'start_time')
            )
        else:
            active_sessions = []

        if active_sessions:
            seen = []
            for s in active_sessions:
                label = s.time_label
                if label not in seen:
                    seen.append(label)
            return seen
        return self.legacy_showtimes

    @property
    def half_price(self):
        return (Decimal(self.price) * Decimal('0.5')).quantize(Decimal('0.01'))

    def __str__(self):
        return self.movie_name


class Room(BaseModel):
    ROOM_TYPE_CHOICES = [
        ('padrao', '2D Padrão'),
        ('3d', '3D'),
        ('imax', 'IMAX'),
        ('vip', 'VIP'),
    ]

    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True)
    room_type = models.CharField(
        max_length=20, choices=ROOM_TYPE_CHOICES, default='padrao'
    )
    rows = models.PositiveSmallIntegerField(
        default=8, validators=[MinValueValidator(1), MaxValueValidator(26)]
    )
    cols = models.PositiveSmallIntegerField(
        default=12, validators=[MinValueValidator(1), MaxValueValidator(24)]
    )
    aisle_after_col = models.PositiveSmallIntegerField(
        default=6, null=True, blank=True
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Sala'
        verbose_name_plural = 'Salas'

    @property
    def seat_rows(self):
        return [chr(65 + idx) for idx in range(self.rows)]

    @property
    def seat_cols(self):
        return list(range(1, self.cols + 1))

    @property
    def valid_seat_codes(self):
        return {f'{row}{col}' for row in self.seat_rows for col in self.seat_cols}

    @property
    def capacity(self):
        return self.rows * self.cols

    def __str__(self):
        return self.name


class Session(BaseModel):
    movie = models.ForeignKey(
        Movie, on_delete=models.CASCADE, related_name='sessions'
    )
    room = models.ForeignKey(
        Room, on_delete=models.PROTECT, related_name='sessions'
    )
    session_date = models.DateField(default=timezone.localdate)
    start_time = models.TimeField()
    price_override = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['session_date', 'start_time', 'room__name']
        verbose_name = 'Sessão'
        verbose_name_plural = 'Sessões'
        constraints = [
            models.UniqueConstraint(
                fields=['room', 'session_date', 'start_time'],
                name='unique_room_date_time',
            )
        ]
        indexes = [
            models.Index(
                fields=['movie', 'is_active', 'session_date', 'start_time'],
                name='idx_session_movie_schedule',
            ),
            models.Index(
                fields=['session_date', 'start_time'],
                name='idx_session_date_time',
            ),
        ]

    @property
    def effective_price(self):
        if self.price_override is not None:
            return self.price_override.quantize(Decimal('0.01'))
        return Decimal(self.movie.price).quantize(Decimal('0.01'))

    @property
    def half_price(self):
        return (self.effective_price * Decimal('0.5')).quantize(Decimal('0.01'))

    @property
    def club_price(self):
        return (self.effective_price * Decimal('0.8')).quantize(Decimal('0.01'))

    @property
    def is_upcoming(self):
        now = timezone.localtime()
        today = now.date()
        if self.session_date > today:
            return True
        if self.session_date == today and self.start_time > now.time():
            return True
        return False

    @property
    def time_label(self):
        return self.start_time.strftime('%H:%M')

    @property
    def date_label(self):
        return self.session_date.strftime('%d/%m')

    def __str__(self):
        return f'{self.movie.movie_name} · {self.room.name} ({self.date_label} {self.time_label})'


class SeatHold(models.Model):
    uid = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True)
    session = models.ForeignKey(
        Session, on_delete=models.CASCADE, related_name='seat_holds'
    )
    seat_code = models.CharField(max_length=10)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='seat_holds',
    )
    session_key = models.CharField(max_length=40, blank=True, default='', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        verbose_name = 'Reserva temporária de poltrona'
        verbose_name_plural = 'Reservas temporárias de poltronas'
        constraints = [
            models.UniqueConstraint(
                fields=['session', 'seat_code'],
                name='unique_session_seat_hold',
            ),
            models.CheckConstraint(
                condition=Q(user__isnull=False) | ~Q(session_key=''),
                name='seathold_requires_owner',
            ),
        ]
        indexes = [
            models.Index(
                fields=['session', 'expires_at'],
                name='idx_seathold_session_exp',
            ),
            models.Index(
                fields=['user', 'session', 'expires_at'],
                name='idx_seathold_user_session',
            ),
        ]

    @property
    def is_expired(self):
        return self.expires_at <= timezone.now()

    def __str__(self):
        return f'Hold {self.seat_code} ({self.session})'


class Comida(models.Model):
    CATEGORY_COMBOS = 'combos'
    CATEGORY_PIPOCAS = 'pipocas'
    CATEGORY_SALGADOS = 'salgados'
    CATEGORY_BEBIDAS = 'bebidas'
    CATEGORY_CHOICES = [
        (CATEGORY_COMBOS, 'Combos'),
        (CATEGORY_PIPOCAS, 'Pipocas'),
        (CATEGORY_SALGADOS, 'Salgados'),
        (CATEGORY_BEBIDAS, 'Bebidas'),
    ]

    nome = models.CharField(max_length=100)
    categoria = models.CharField(
        max_length=20, choices=CATEGORY_CHOICES, default=CATEGORY_COMBOS
    )
    descricao = models.CharField(max_length=180, blank=True, default='')
    destaque = models.CharField(max_length=40, blank=True, default='')
    preco = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    imagem = models.ImageField(upload_to='comidas/', blank=True, null=True)
    imagem_estatica = models.CharField(max_length=160, blank=True, default='')

    class Meta:
        ordering = ['categoria', 'nome']
        verbose_name = 'Item da Bomboniere'
        verbose_name_plural = 'Itens da Bomboniere'

    @property
    def image_url(self):
        if self.imagem:
            return self.imagem.url
        if self.imagem_estatica:
            return static(self.imagem_estatica)
        return ''

    def __str__(self):
        return self.nome


class Coupon(BaseModel):
    code = models.CharField(max_length=32, unique=True)
    description = models.CharField(max_length=140, blank=True, default='')
    discount_percent = models.PositiveSmallIntegerField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(80)]
    )
    discount_fixed = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    min_order_amount = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    is_active = models.BooleanField(default=True)
    valid_until = models.DateField(null=True, blank=True)
    max_uses = models.PositiveIntegerField(null=True, blank=True)
    uses_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['code']
        verbose_name = 'Cupom promocional'
        verbose_name_plural = 'Cupons promocionais'

    def validate_for_subtotal(self, subtotal):
        today = timezone.localdate()
        if not self.is_active:
            return False, 'Este cupom não está mais ativo.'
        if self.valid_until and self.valid_until < today:
            return False, 'Este cupom está expirado.'
        if self.max_uses is not None and self.uses_count >= self.max_uses:
            return False, 'Este cupom atingiu o limite máximo de usos.'
        if subtotal < self.min_order_amount:
            return (
                False,
                f'Pedido mínimo de R$ {self.min_order_amount:.2f} para usar este cupom.',
            )
        return True, ''

    def compute_discount(self, subtotal):
        ok, _ = self.validate_for_subtotal(subtotal)
        if not ok or subtotal <= Decimal('0.00'):
            return Decimal('0.00')
        pct = (subtotal * Decimal(self.discount_percent) / Decimal('100')).quantize(
            Decimal('0.01')
        )
        raw = pct + self.discount_fixed
        return min(subtotal, max(Decimal('0.00'), raw)).quantize(Decimal('0.01'))

    def __str__(self):
        return self.code


class Cart(BaseModel):
    user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='cart'
    )
    is_paid = models.BooleanField(default=False)
    coupon = models.ForeignKey(
        Coupon, null=True, blank=True, on_delete=models.SET_NULL, related_name='carts'
    )

    @property
    def total_tickets(self):
        return sum(item.quantity for item in self.cart_items.all())

    @property
    def tickets_subtotal(self):
        total = Decimal('0.00')
        for item in self.cart_items.select_related('movie', 'session').all():
            total += item.subtotal
        return total.quantize(Decimal('0.01'))

    @property
    def foods_subtotal(self):
        total = Decimal('0.00')
        for item in self.food_items.select_related('comida').all():
            total += item.subtotal
        return total.quantize(Decimal('0.01'))

    @property
    def subtotal_before_discount(self):
        return (self.tickets_subtotal + self.foods_subtotal).quantize(Decimal('0.01'))

    @property
    def discount_amount(self):
        if not self.coupon_id or not self.coupon:
            return Decimal('0.00')
        return self.coupon.compute_discount(self.subtotal_before_discount)

    @property
    def total_price(self):
        return max(
            Decimal('0.00'),
            (self.subtotal_before_discount - self.discount_amount).quantize(Decimal('0.01')),
        )


class CartItems(BaseModel):
    TICKET_INTEIRA = 'inteira'
    TICKET_MEIA = 'meia'
    TICKET_CLUBE = 'clube'
    TICKET_TYPE_CHOICES = [
        (TICKET_INTEIRA, 'Inteira'),
        (TICKET_MEIA, 'Meia-entrada'),
        (TICKET_CLUBE, 'Clube CineFDS'),
    ]

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='cart_items')
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE)
    session = models.ForeignKey(
        Session,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cart_items',
    )
    ticket_type = models.CharField(
        max_length=10, choices=TICKET_TYPE_CHOICES, default=TICKET_INTEIRA
    )
    quantity = models.PositiveIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(10)]
    )
    showtime = models.CharField(max_length=10, blank=True, default='')

    @property
    def unit_price(self):
        base = (
            self.session.effective_price
            if self.session_id and self.session
            else Decimal(self.movie.price)
        )
        if self.ticket_type == self.TICKET_MEIA:
            return (base * Decimal('0.5')).quantize(Decimal('0.01'))
        if self.ticket_type == self.TICKET_CLUBE:
            return (base * Decimal('0.8')).quantize(Decimal('0.01'))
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
    idempotency_key = models.CharField(
        max_length=64, unique=True, null=True, blank=True
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    movie = models.ForeignKey(Movie, on_delete=models.SET_NULL, null=True, blank=True)
    session = models.ForeignKey(
        Session, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders'
    )
    movie_name_snapshot = models.CharField(max_length=120)
    room_name_snapshot = models.CharField(max_length=60, blank=True, default='')
    room_type_snapshot = models.CharField(max_length=20, blank=True, default='')
    session_date_snapshot = models.DateField(null=True, blank=True)
    showtime = models.CharField(max_length=10, blank=True, default='')
    seats_summary = models.CharField(max_length=255, blank=True, default='')
    tickets_summary = models.TextField(blank=True, default='')
    foods_summary = models.TextField(blank=True, default='')
    coupon_code = models.CharField(max_length=32, blank=True, default='')
    discount_amount = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal('0.00')
    )
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES)
    payer_name = models.CharField(max_length=120)
    payer_document = models.CharField(max_length=20, blank=True, default='')
    total_amount = models.DecimalField(max_digits=8, decimal_places=2)
    checked_in_at = models.DateTimeField(null=True, blank=True, db_index=True)
    checked_in_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='validated_orders',
    )

    class Meta:
        ordering = ['-created_at', '-uid']

    @property
    def is_checked_in(self):
        return self.checked_in_at is not None

    def save(self, *args, **kwargs):
        if not self.code:
            for _ in range(10):
                candidate = f'FDS-{secrets.token_hex(3).upper()}'
                if not Order.objects.filter(code=candidate).exists():
                    self.code = candidate
                    break
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.code} · {self.movie_name_snapshot}'


class SeatReservation(BaseModel):
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name='seat_reservations'
    )
    movie = models.ForeignKey(
        Movie, on_delete=models.CASCADE, related_name='seat_reservations'
    )
    session = models.ForeignKey(
        Session,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='seat_reservations',
    )
    showtime = models.CharField(max_length=10, default='Padrão')
    seat_code = models.CharField(max_length=10)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['session', 'seat_code'],
                condition=Q(session__isnull=False),
                name='unique_session_seat',
            ),
            models.UniqueConstraint(
                fields=['movie', 'showtime', 'seat_code'],
                condition=Q(session__isnull=True),
                name='unique_legacy_movie_showtime_seat',
            ),
        ]

    def __str__(self):
        return f'{self.movie.movie_name} ({self.showtime}) · {self.seat_code}'


class AuditLog(models.Model):
    ACTION_CHOICES = [
        ('create', 'Criação'),
        ('update', 'Edição'),
        ('delete', 'Exclusão'),
        ('ticket_checkin', 'Check-in validado'),
        ('ticket_checkin_replay', 'Tentativa de reentrada'),
        ('ticket_checkin_invalid', 'Ingresso inválido/adulterado'),
    ]

    uid = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True)
    actor = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='audit_logs',
    )
    actor_username = models.CharField(max_length=150, blank=True, default='')
    action = models.CharField(max_length=40, choices=ACTION_CHOICES)
    entity_type = models.CharField(max_length=40)
    entity_id = models.CharField(max_length=64, blank=True, default='', db_index=True)
    entity_label = models.CharField(max_length=160, blank=True, default='')
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Registro de auditoria'
        verbose_name_plural = 'Registros de auditoria'
        indexes = [
            models.Index(
                fields=['entity_type', 'created_at'],
                name='idx_audit_entity_created',
            ),
            models.Index(
                fields=['action', 'created_at'],
                name='idx_audit_action_created',
            ),
        ]

    def __str__(self):
        return f'[{self.action}] {self.entity_type} {self.entity_label} por {self.actor_username}'
