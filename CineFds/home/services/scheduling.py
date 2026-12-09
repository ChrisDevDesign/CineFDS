from datetime import datetime

from django.utils import timezone

from home.models import Room, Session


def get_default_room():
    room, _ = Room.objects.get_or_create(
        slug='sala-1',
        defaults={
            'name': 'Sala 1 · Padrão',
            'room_type': 'padrao',
            'rows': 8,
            'cols': 12,
            'aisle_after_col': 6,
            'is_active': True,
        },
    )
    return room


def get_available_room(session_date, start_time, preferred_room=None):
    if preferred_room and not Session.objects.filter(
        room=preferred_room, session_date=session_date, start_time=start_time
    ).exists():
        return preferred_room

    busy_room_ids = set(
        Session.objects.filter(
            session_date=session_date, start_time=start_time
        ).values_list('room_id', flat=True)
    )
    free_room = (
        Room.objects.filter(is_active=True)
        .exclude(uid__in=busy_room_ids)
        .order_by('name')
        .first()
    )
    if free_room:
        return free_room

    if not Room.objects.exists():
        return get_default_room()

    # Cria sala auxiliar se todas as salas cadastradas já estiverem ocupadas no slot
    idx = Room.objects.count() + 1
    while Room.objects.filter(slug=f'sala-{idx}').exists():
        idx += 1
    return Room.objects.create(
        slug=f'sala-{idx}',
        name=f'Sala {idx} · Padrão',
        room_type='padrao',
        rows=8,
        cols=12,
        aisle_after_col=6,
        is_active=True,
    )


def sync_movie_legacy_showtimes(movie, session_date=None, preferred_room=None):
    """Sincroniza horario1..4 do filme para registros Session sem duplicar nem apagar sessões vendidas."""
    target_date = session_date or timezone.localdate()
    desired_times = [
        slot
        for slot in (movie.horario1, movie.horario2, movie.horario3, movie.horario4)
        if slot is not None
    ]

    existing_today = {
        s.start_time: s
        for s in Session.objects.filter(movie=movie, session_date=target_date)
    }

    created_or_active = []
    for slot in desired_times:
        if slot in existing_today:
            sess = existing_today[slot]
            if not sess.is_active:
                sess.is_active = True
                sess.save(update_fields=['is_active'])
            created_or_active.append(sess)
        else:
            room = get_available_room(
                target_date, slot, preferred_room=preferred_room
            )
            sess = Session.objects.create(
                movie=movie,
                room=room,
                session_date=target_date,
                start_time=slot,
                is_active=True,
            )
            created_or_active.append(sess)

    # Desativa sessões removidas do dia atual se não estiverem mais em desired_times
    desired_set = set(desired_times)
    for slot, sess in existing_today.items():
        if slot not in desired_set and sess.is_active:
            if sess.orders.exists() or sess.seat_reservations.exists():
                sess.is_active = False
                sess.save(update_fields=['is_active'])
            else:
                sess.delete()

    return created_or_active


def resolve_session(movie, session_uid=None, showtime_str=None, ensure=True):
    """Resolve uma Session concreta a partir de session_uid ou showtime HH:MM legado."""
    if session_uid:
        sess = (
            Session.objects.select_related('room', 'movie')
            .filter(uid=session_uid, movie=movie, is_active=True)
            .first()
        )
        if sess:
            return sess

    today = timezone.localdate()
    qs = Session.objects.select_related('room', 'movie').filter(
        movie=movie, is_active=True
    )

    if showtime_str:
        clean = showtime_str.strip()
        try:
            parsed_time = datetime.strptime(clean, '%H:%M').time()
        except ValueError:
            parsed_time = None

        if parsed_time is not None:
            match = (
                qs.filter(start_time=parsed_time, session_date__gte=today)
                .order_by('session_date', 'room__name')
                .first()
            )
            if not match:
                match = (
                    qs.filter(start_time=parsed_time)
                    .order_by('-session_date', 'room__name')
                    .first()
                )
            if match:
                return match
            if ensure:
                room = get_available_room(today, parsed_time)
                return Session.objects.create(
                    movie=movie,
                    room=room,
                    session_date=today,
                    start_time=parsed_time,
                    is_active=True,
                )

    # Garante sincronização se o filme foi criado diretamente via ORM com horario1..4
    if ensure and movie.legacy_showtimes and not qs.exists():
        synced = sync_movie_legacy_showtimes(movie, session_date=today)
        if showtime_str:
            for s in synced:
                if s.time_label == showtime_str.strip():
                    return s
        if synced:
            return synced[0]

    upcoming = qs.filter(session_date__gte=today).order_by('session_date', 'start_time').first()
    return upcoming or qs.order_by('-session_date', 'start_time').first()
