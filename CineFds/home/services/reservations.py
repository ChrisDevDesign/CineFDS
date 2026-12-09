from datetime import timedelta
import secrets
import time

from django.conf import settings
from django.db import IntegrityError, OperationalError, connection, transaction
from django.db.models import Q
from django.utils import timezone

from home.models import Order, SeatHold, SeatReservation, Session


class SeatConflictError(Exception):
    def __init__(self, message, *, occupied=None, held_by_other=None):
        super().__init__(message)
        self.occupied = list(occupied or [])
        self.held_by_other = list(held_by_other or [])


class SessionInactiveError(Exception):
    pass


def get_hold_ttl_seconds():
    return int(getattr(settings, 'SEAT_HOLD_TTL_SECONDS', 600))


def lock_session(session_uid):
    qs = Session.objects.select_related('room', 'movie')
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs.get(uid=session_uid)


def cleanup_expired_holds(session=None):
    now = timezone.now()
    qs = SeatHold.objects.filter(expires_at__lte=now)
    if session is not None:
        qs = qs.filter(session=session)
    deleted_count, _ = qs.delete()
    return deleted_count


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

    def _op():
        with transaction.atomic():
            session = lock_session(session_uid)
            if not session.is_active:
                raise SessionInactiveError('Esta sessão não está mais ativa.')

            cleanup_expired_holds(session=session)
            now = timezone.now()
            expires_at = now + timedelta(seconds=ttl_seconds)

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

            if replace_existing and owner_q:
                SeatHold.objects.filter(session=session).filter(owner_q).exclude(
                    seat_code__in=ordered_codes
                ).delete()

            owner_user = user if (user and getattr(user, 'is_authenticated', False)) else None
            for code in ordered_codes:
                SeatHold.objects.update_or_create(
                    session=session,
                    seat_code=code,
                    defaults={
                        'user': owner_user,
                        'session_key': session_key or '',
                        'expires_at': expires_at,
                    },
                )

            return {
                'session': session,
                'seats': ordered_codes,
                'expires_at': expires_at,
                'ttl_seconds': ttl_seconds,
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


def generate_order_code():
    while True:
        code = f'FDS-{secrets.token_hex(3).upper()}'
        if not Order.objects.filter(code=code).exists():
            return code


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
    """Cria Order e SeatReservations atomicamente com suporte a idempotência e lock."""
    ordered_seats = sorted(dict.fromkeys(s.strip().upper() for s in selected_seats if s.strip()))

    def _finalize():
        with transaction.atomic():
            if session_obj is not None:
                locked_session = lock_session(session_obj.uid)
                cleanup_expired_holds(session=locked_session)
            else:
                locked_session = None

            # Re-check idempotente dentro da transação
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

            now = timezone.now()
            if locked_session is not None:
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
                f'{it.quantity}× {it.get_ticket_type_display()}' for it in items
            )
            foods_summary = ', '.join(
                f'{fi.quantity}× {fi.comida.nome}' for fi in food_items
            )

            order = Order.objects.create(
                code=generate_order_code(),
                idempotency_key=idempotency_key or None,
                user=user,
                movie=movie,
                session=locked_session,
                movie_name_snapshot=movie.movie_name,
                room_name_snapshot=locked_session.room.name if locked_session else '',
                session_date_snapshot=locked_session.session_date if locked_session else None,
                showtime=showtime,
                seats_summary=', '.join(selected_seats),
                tickets_summary=tickets_summary,
                foods_summary=foods_summary,
                payment_method=payment_method,
                payer_name=payer_name,
                payer_document=payer_document,
                total_amount=cart_obj.total_price,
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
        # Fora da transação atômica (obrigatório para PostgreSQL): verifica se foi corrida idempotente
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
