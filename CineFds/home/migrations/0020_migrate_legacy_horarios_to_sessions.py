from django.db import migrations
from django.utils import timezone


def forwards(apps, schema_editor):
    Room = apps.get_model('home', 'Room')
    Movie = apps.get_model('home', 'Movie')
    Session = apps.get_model('home', 'Session')
    CartItems = apps.get_model('home', 'CartItems')
    Order = apps.get_model('home', 'Order')
    SeatReservation = apps.get_model('home', 'SeatReservation')

    today = timezone.localdate()

    default_room, _ = Room.objects.get_or_create(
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

    def pick_free_room(session_date, start_time):
        busy = set(
            Session.objects.filter(
                session_date=session_date, start_time=start_time
            ).values_list('room_id', flat=True)
        )
        room = Room.objects.filter(is_active=True).exclude(uid__in=busy).order_by('name').first()
        if room:
            return room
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

    movie_slot_map = {}
    for movie in Movie.objects.all():
        for slot in (movie.horario1, movie.horario2, movie.horario3, movie.horario4):
            if slot is None:
                continue
            existing = Session.objects.filter(
                movie=movie, session_date=today, start_time=slot
            ).first()
            if not existing:
                room = pick_free_room(today, slot)
                existing = Session.objects.create(
                    movie=movie,
                    room=room,
                    session_date=today,
                    start_time=slot,
                    is_active=True,
                )
            movie_slot_map[(movie.uid, slot.strftime('%H:%M'))] = existing

    for item in CartItems.objects.filter(session__isnull=True):
        sess = movie_slot_map.get((item.movie_id, (item.showtime or '').strip()))
        if sess:
            item.session = sess
            item.save(update_fields=['session'])

    for order in Order.objects.filter(session__isnull=True):
        if order.movie_id:
            sess = movie_slot_map.get((order.movie_id, (order.showtime or '').strip()))
            if sess:
                order.session = sess
                order.room_name_snapshot = sess.room.name
                order.session_date_snapshot = sess.session_date
                order.save(
                    update_fields=[
                        'session',
                        'room_name_snapshot',
                        'session_date_snapshot',
                    ]
                )

    for res in SeatReservation.objects.filter(session__isnull=True):
        sess = movie_slot_map.get((res.movie_id, (res.showtime or '').strip()))
        if sess:
            res.session = sess
            res.save(update_fields=['session'])


def backwards(apps, schema_editor):
    Movie = apps.get_model('home', 'Movie')
    Session = apps.get_model('home', 'Session')
    CartItems = apps.get_model('home', 'CartItems')
    Order = apps.get_model('home', 'Order')
    SeatReservation = apps.get_model('home', 'SeatReservation')

    for movie in Movie.objects.all():
        times = []
        for sess in Session.objects.filter(movie=movie, is_active=True).order_by('start_time'):
            if sess.start_time not in times:
                times.append(sess.start_time)
            if len(times) == 4:
                break
        if times:
            movie.horario1 = times[0] if len(times) > 0 else None
            movie.horario2 = times[1] if len(times) > 1 else None
            movie.horario3 = times[2] if len(times) > 2 else None
            movie.horario4 = times[3] if len(times) > 3 else None
            movie.save(update_fields=['horario1', 'horario2', 'horario3', 'horario4'])

    SeatReservation.objects.update(session=None)
    Order.objects.update(session=None)
    CartItems.objects.update(session=None)


class Migration(migrations.Migration):

    dependencies = [
        ('home', '0019_room_session_seathold_audit_qr'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
