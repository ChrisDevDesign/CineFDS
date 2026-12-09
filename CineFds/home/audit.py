from .models import AuditLog
from .ratelimit import get_client_ip


def snapshot_movie(movie):
    return {
        'movie_name': movie.movie_name,
        'category': movie.category.category_name if movie.category_id else '',
        'price': movie.price,
        'rating': movie.rating,
        'duration_minutes': movie.duration_minutes,
        'showtimes': movie.legacy_showtimes,
    }


def snapshot_session(session):
    return {
        'movie': session.movie.movie_name if session.movie_id else '',
        'room': session.room.name if session.room_id else '',
        'session_date': session.session_date.isoformat() if session.session_date else '',
        'start_time': session.time_label if session.start_time else '',
        'price_override': str(session.price_override) if session.price_override is not None else None,
        'is_active': session.is_active,
    }


def compute_diff(before, after):
    diff = {}
    keys = set(before.keys()) | set(after.keys())
    for key in sorted(keys):
        old_val = before.get(key)
        new_val = after.get(key)
        if old_val != new_val:
            diff[key] = {'old': old_val, 'new': new_val}
    return diff


def log_admin_action(
    request,
    *,
    action,
    entity_type,
    entity_id='',
    entity_label='',
    changes=None,
):
    actor = request.user if (request and request.user.is_authenticated) else None
    username = actor.username if actor else 'anonymous'
    ip = get_client_ip(request) if request else None
    return AuditLog.objects.create(
        actor=actor,
        actor_username=username,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or ''),
        entity_label=str(entity_label or '')[:160],
        changes=changes or {},
        ip_address=ip,
    )
