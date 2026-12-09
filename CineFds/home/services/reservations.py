from datetime import timedelta
from decimal import Decimal
import time

from django.conf import settings
from django.db import IntegrityError, OperationalError, connection, transaction
from django.db.models import F, Q
from django.utils import timezone

from home.models import Coupon, Order, SeatHold, SeatReservation, Session


class SeatConflictError(Exception):
    def __init__(self, message, *, occupied=None, held_by_other=None):
        super().__init__(message)
        self.occupied = list(occupied or [])
        self.held_by_other = list(held_by_other or [])


class SessionInactiveError(Exception):
    pass


class HoldLimitError(Exception):
    pass


def get_hold_ttl_seconds():
    return int(getattr(settings, 'SEAT_HOLD_TTL_SECONDS', 600))


def get_hold_max_per_user():
    return int(getattr(settings, 'SEAT_HOLD_MAX_PER_USER', 10))


def get_hold_max_lifetime_seconds():
    return int(getattr(settings, 'SEAT_HOLD_MAX_LIFETIME_SECONDS', 1800))


def lock_session(session_uid):
    qs = Session.objects.select_related('room', 'movie')
    if connection.features.has_select_for_update:
        # M10: trava apenas a linha de Session no Postgres, sem bloquear Movie e Room
        qs = qs.select_for_update(of=('self',))
    return qs.get(uid=session_uid)


def cleanup_expired_holds(session=None):
    now = timezone.now()
    qs = SeatHold.objects.filter(expires_at__lte=now)
    if session is not None:
        qs = qs.filter(session=session)
    deleted_count, _ = qs.delete()
    return deleted_count


def _run_with_sqlite_retry(fn, max_attempts=6):
    """Serializa contendas de lock em SQLite sem afetar PostgreSQL (que usa FOR UPDATE)."""
    for attempt in range(max_attempts):
        try:
            return fn()
        except OperationalError as exc:
            if (
                connection.vendor == 'sqlite'
                and 'locked' in str(exc).lower()
                and attempt < max_attempts - 1
            ):
                time.sleep(0.02 * (attempt + 1))
                continue
            raise


def get_session_seat_map(session, user=None, session_key=''):
    now = timezone.now()
    occupied = set(
        SeatReservation.objects.filter(session=session).values_list(
            'seat_code', flat=True
        )
    )
    active_holds = list(
        SeatHold.objects.filter(session=session, expires_at__gt=now).select_related(
            'user'
        )
    )

    hold_map = {}
    for hold in active_holds:
        is_mine = False
        if user and getattr(user, 'is_authenticated', False) and hold.user_id == user.id:
            is_mine = True
        elif session_key and hold.session_key and hold.session_key == session_key:
            is_mine = True
        hold_map[hold.seat_code] = {
            'held_by_me': is_mine,
            'expires_at': hold.expires_at,
        }

    room = session.room
    seats = []
    available_count = 0
    occupied_count = 0
    held_count = 0

    for row in room.seat_rows:
        for col in room.seat_cols:
            code = f'{row}{col}'
            if code in occupied:
                status = 'occupied'
                held_by_me = False
                expires_at = None
                occupied_count += 1
            elif code in hold_map:
                status = 'held'
                held_by_me = hold_map[code]['held_by_me']
                expires_at = hold_map[code]['expires_at']
                held_count += 1
            else:
                status = 'available'
                held_by_me = False
                expires_at = None
                available_count += 1

            seats.append(
                {
                    'code': code,
                    'row': row,
                    'col': col,
                    'status': status,
                    'held_by_me': held_by_me,
                    'hold_expires_at': expires_at.isoformat() if expires_at else None,
                }
            )

    return {
        'server_time': now,
        'hold_ttl_seconds': get_hold_ttl_seconds(),
        'summary': {
            'total': room.capacity,
            'available': available_count,
            'occupied': occupied_count,
            'held': held_count,
        },
        'occupied_codes': occupied,
        'held_by_other_codes': {
            code for code, info in hold_map.items() if not info['held_by_me']
        },
        'held_by_me_codes': [
            code for code, info in hold_map.items() if info['held_by_me']
        ],
        'my_hold_expires_at': min(
            (info['expires_at'] for info in hold_map.values() if info['held_by_me']),
            default=None,
        ),
        'seats': seats,
    }


def acquire_seat_holds(
    session_uid,
    seat_codes,
    *,
    user=None,
    session_key='',
    replace_existing=True,
):
    ordered_codes = sorted(dict.fromkeys(c.strip().upper() for c in seat_codes if c.strip()))
    ttl_seconds = get_hold_ttl_seconds()
    max_per_user = get_hold_max_per_user()
    max_lifetime = get_hold_max_lifetime_seconds()

    def _op():
        with transaction.atomic():
            session = lock_session(session_uid)
            if not session.is_active or not session.is_upcoming:
                raise SessionInactiveError(
                    'Esta sessão não está mais disponível para reservas.'
                )

            cleanup_expired_holds(session=session)
            now = timezone.now()
            desired_expires_at = now + timedelta(seconds=ttl_seconds)

            occupied = set(
                SeatReservation.objects.filter(
                    session=session, seat_code__in=ordered_codes
                ).values_list('seat_code', flat=True)
            )
            if occupied:
                raise SeatConflictError(
                    'Um dos assentos escolhidos já foi reservado. Escolha outra poltrona.',
                    occupied=sorted(occupied),
                )

            owner_q = Q()
            if user and getattr(user, 'is_authenticated', False):
                owner_q |= Q(user=user)
            elif session_key:
                owner_q |= Q(session_key=session_key)

            held_by_other = set(
                SeatHold.objects.filter(
                    session=session,
                    seat_code__in=ordered_codes,
                    expires_at__gt=now,
                )
                .exclude(owner_q)
                .values_list('seat_code', flat=True)
            )
            if held_by_other:
                raise SeatConflictError(
                    'Um dos assentos está temporariamente reservado por outro cliente.',
                    held_by_other=sorted(held_by_other),
                )

            existing_mine = (
                list(
                    SeatHold.objects.filter(session=session, expires_at__gt=now).filter(
                        owner_q
                    )
                )
                if owner_q
                else []
            )
            existing_mine_by_code = {h.seat_code: h for h in existing_mine}

            # A2: Teto global por usuário e sessão (impede travar a sala com replace_existing=False)
            if replace_existing:
                projected_codes = set(ordered_codes)
            else:
                projected_codes = set(existing_mine_by_code.keys()) | set(ordered_codes)

            if len(projected_codes) > max_per_user:
                raise HoldLimitError(
                    f'Limite máximo de {max_per_user} poltronas reservadas por usuário nesta sessão.'
                )

            if replace_existing and owner_q:
                SeatHold.objects.filter(session=session).filter(owner_q).exclude(
                    seat_code__in=ordered_codes
                ).delete()

            owner_user = user if (user and getattr(user, 'is_authenticated', False)) else None
            effective_expirations = []
            for code in ordered_codes:
                prev = existing_mine_by_code.get(code)
                if prev is not None:
                    # A2: Teto absoluto de vida do hold a partir do created_at original
                    hard_cap = prev.created_at + timedelta(seconds=max_lifetime)
                    if hard_cap <= now:
                        raise HoldLimitError(
                            'O tempo máximo de renovação para esta reserva foi atingido. '
                            'Conclua o pagamento ou selecione novas poltronas.'
                        )
                    seat_expires = min(desired_expires_at, hard_cap)
                else:
                    seat_expires = desired_expires_at

                SeatHold.objects.update_or_create(
                    session=session,
                    seat_code=code,
                    defaults={
                        'user': owner_user,
                        'session_key': session_key or '',
                        'expires_at': seat_expires,
                    },
                )
                effective_expirations.append(seat_expires)

            final_expires = min(effective_expirations) if effective_expirations else desired_expires_at
            return {
                'session': session,
                'seats': ordered_codes,
                'expires_at': final_expires,
                'ttl_seconds': max(1, int((final_expires - now).total_seconds())),
            }

    try:
        return _run_with_sqlite_retry(_op)
    except IntegrityError as exc:
        raise SeatConflictError(
            'Um dos assentos acabou de ser reservado por outro cliente. Tente novamente.',
            held_by_other=ordered_codes,
        ) from exc


def release_seat_holds(session_uid, *, user=None, session_key='', seat_codes=None):
    owner_q = Q()
    if user and getattr(user, 'is_authenticated', False):
        owner_q |= Q(user=user)
    elif session_key:
        owner_q |= Q(session_key=session_key)

    if not owner_q:
        return [], []

    qs = SeatHold.objects.filter(session_id=session_uid).filter(owner_q)
    if seat_codes:
        norm = [c.strip().upper() for c in seat_codes if c.strip()]
        target_qs = qs.filter(seat_code__in=norm)
    else:
        target_qs = qs

    released = list(target_qs.values_list('seat_code', flat=True))
    target_qs.delete()

    remaining = list(
        SeatHold.objects.filter(
            session_id=session_uid, expires_at__gt=timezone.now()
        )
        .filter(owner_q)
        .values_list('seat_code', flat=True)
    )
    return sorted(released), sorted(remaining)


def finalize_checkout_order(
    *,
    cart_obj,
    user,
    session_obj,
    movie,
    showtime,
    selected_seats,
    items,
    food_items,
    payment_method,
    payer_name,
    payer_document,
    idempotency_key,
    session_key='',
):
    """Cria Order e SeatReservations atomicamente com lock, revalidação de sessão/hold e cupom."""
    ordered_seats = sorted(dict.fromkeys(s.strip().upper() for s in selected_seats if s.strip()))

    def _finalize():
        with transaction.atomic():
            if session_obj is not None:
                locked_session = lock_session(session_obj.uid)
                cleanup_expired_holds(session=locked_session)
            else:
                locked_session = None

            if idempotency_key:
                existing = Order.objects.filter(
                    idempotency_key=idempotency_key, user=user
                ).first()
                if existing:
                    return existing, False

            cart_obj.refresh_from_db()
            if cart_obj.is_paid:
                existing = (
                    Order.objects.filter(idempotency_key=idempotency_key, user=user).first()
                    if idempotency_key
                    else None
                )
                if existing:
                    return existing, False
                raise SeatConflictError('Este carrinho já foi finalizado anteriormente.')

            # M11: revalida contagem de ingressos vs assentos sob lock
            live_items = list(
                cart_obj.cart_items.select_related('movie', 'session').all()
            )
            live_foods = list(cart_obj.food_items.select_related('comida').all())
            live_tickets_count = sum(it.quantity for it in live_items)
            if not live_items or len(ordered_seats) != live_tickets_count:
                raise SeatConflictError(
                    'A quantidade de assentos não corresponde aos ingressos do carrinho. '
                    'Selecione novamente suas poltronas.'
                )

            now = timezone.now()
            if locked_session is not None:
                # M1 / C2: sessão precisa estar ativa e futura no momento do pagamento
                if not locked_session.is_active or not locked_session.is_upcoming:
                    raise SessionInactiveError(
                        'Esta sessão não está mais disponível para compra.'
                    )

                occupied = set(
                    SeatReservation.objects.filter(
                        session=locked_session, seat_code__in=ordered_seats
                    ).values_list('seat_code', flat=True)
                )
                if occupied:
                    raise SeatConflictError(
                        'Um dos assentos foi reservado enquanto você finalizava. Escolha novas poltronas.',
                        occupied=sorted(occupied),
                    )

                owner_q = Q(user=user)
                if session_key:
                    owner_q |= Q(session_key=session_key)

                held_by_other = set(
                    SeatHold.objects.filter(
                        session=locked_session,
                        seat_code__in=ordered_seats,
                        expires_at__gt=now,
                    )
                    .exclude(owner_q)
                    .values_list('seat_code', flat=True)
                )
                if held_by_other:
                    raise SeatConflictError(
                        'Um dos assentos está reservado por outro cliente. Escolha novas poltronas.',
                        held_by_other=sorted(held_by_other),
                    )

                # M1: exige hold próprio ativo no servidor (impede bypass do timer JS)
                my_active_holds = set(
                    SeatHold.objects.filter(
                        session=locked_session,
                        seat_code__in=ordered_seats,
                        expires_at__gt=now,
                    )
                    .filter(owner_q)
                    .values_list('seat_code', flat=True)
                )
                if my_active_holds != set(ordered_seats):
                    raise SeatConflictError(
                        'Sua reserva temporária expirou. Selecione novamente suas poltronas.',
                        held_by_other=sorted(set(ordered_seats) - my_active_holds),
                    )
            else:
                occupied = set(
                    SeatReservation.objects.filter(
                        movie=movie, showtime=showtime, seat_code__in=ordered_seats
                    ).values_list('seat_code', flat=True)
                )
                if occupied:
                    raise SeatConflictError(
                        'Um dos assentos foi reservado enquanto você finalizava. Escolha novas poltronas.',
                        occupied=sorted(occupied),
                    )

            tickets_summary = ', '.join(
                f'{it.quantity}× {it.get_ticket_type_display()}' for it in live_items
            )
            foods_summary = ', '.join(
                f'{fi.quantity}× {fi.comida.nome}' for fi in live_foods
            )

            subtotal = cart_obj.subtotal_before_discount
            coupon_code = ''
            discount_amount = Decimal('0.00')
            if cart_obj.coupon_id:
                coupon_obj = Coupon.objects.filter(pk=cart_obj.coupon_id).first()
                if coupon_obj:
                    ok_coupon, _ = coupon_obj.validate_for_subtotal(subtotal)
                    if ok_coupon:
                        discount_amount = coupon_obj.compute_discount(subtotal)
                        coupon_code = coupon_obj.code
                        Coupon.objects.filter(pk=coupon_obj.pk).update(
                            uses_count=F('uses_count') + 1
                        )

            total_amount = max(
                Decimal('0.00'), (subtotal - discount_amount).quantize(Decimal('0.01'))
            )

            order = Order.objects.create(
                idempotency_key=idempotency_key or None,
                user=user,
                movie=movie,
                session=locked_session,
                movie_name_snapshot=movie.movie_name,
                room_name_snapshot=locked_session.room.name if locked_session else '',
                room_type_snapshot=(
                    locked_session.room.get_room_type_display() if locked_session else ''
                ),
                session_date_snapshot=locked_session.session_date if locked_session else None,
                showtime=showtime,
                seats_summary=', '.join(selected_seats),
                tickets_summary=tickets_summary,
                foods_summary=foods_summary,
                coupon_code=coupon_code,
                discount_amount=discount_amount,
                payment_method=payment_method,
                payer_name=payer_name,
                payer_document=payer_document,
                total_amount=total_amount,
            )

            for seat_code in ordered_seats:
                SeatReservation.objects.create(
                    order=order,
                    movie=movie,
                    session=locked_session,
                    showtime=showtime,
                    seat_code=seat_code,
                )

            if locked_session is not None:
                SeatHold.objects.filter(
                    session=locked_session, seat_code__in=ordered_seats
                ).delete()

            cart_obj.is_paid = True
            cart_obj.save(update_fields=['is_paid'])
            return order, True

    try:
        return _run_with_sqlite_retry(_finalize)
    except IntegrityError as exc:
        if idempotency_key:
            existing = Order.objects.filter(
                idempotency_key=idempotency_key, user=user
            ).first()
            if existing:
                return existing, False
        raise SeatConflictError(
            'Não foi possível reservar os assentos selecionados. Tente novamente.',
            occupied=ordered_seats,
        ) from exc
