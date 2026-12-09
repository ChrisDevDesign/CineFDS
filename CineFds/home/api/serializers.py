def serialize_room(room):
    return {
        'uid': str(room.uid),
        'name': room.name,
        'slug': room.slug,
        'room_type': room.room_type,
        'room_type_display': room.get_room_type_display(),
        'rows': room.rows,
        'cols': room.cols,
        'aisle_after_col': room.aisle_after_col,
        'capacity': room.capacity,
    }


def serialize_session_brief(session):
    return {
        'uid': str(session.uid),
        'session_date': session.session_date.isoformat(),
        'start_time': session.time_label,
        'effective_price': f'{session.effective_price:.2f}',
        'half_price': f'{session.half_price:.2f}',
        'room': serialize_room(session.room),
    }


def serialize_movie(movie, sessions=None):
    if sessions is None:
        prefetched = getattr(movie, '_prefetched_objects_cache', {})
        if 'sessions' in prefetched:
            sessions = [s for s in prefetched['sessions'] if s.is_active]
        else:
            sessions = list(
                movie.sessions.filter(is_active=True)
                .select_related('room')
                .order_by('session_date', 'start_time')
            )

    return {
        'uid': str(movie.uid),
        'movie_name': movie.movie_name,
        'category': {
            'uid': str(movie.category.uid),
            'name': movie.category.category_name,
        },
        'price': f'{movie.price:.2f}',
        'half_price': f'{movie.half_price:.2f}',
        'rating': movie.rating,
        'duration_minutes': movie.duration_minutes,
        'duration_display': movie.get_duration_display,
        'poster_url': movie.images,
        'sinopse': movie.sinopse,
        'sessions': [serialize_session_brief(s) for s in sessions],
    }


def serialize_order(order):
    seats = [r.seat_code for r in order.seat_reservations.all()]
    if not seats and order.seats_summary:
        seats = [s.strip() for s in order.seats_summary.split(',') if s.strip()]

    return {
        'uid': str(order.uid),
        'code': order.code,
        'movie_uid': str(order.movie_id) if order.movie_id else None,
        'movie_name': order.movie_name_snapshot,
        'session_uid': str(order.session_id) if order.session_id else None,
        'room_name': order.room_name_snapshot,
        'session_date': order.session_date_snapshot.isoformat()
        if order.session_date_snapshot
        else None,
        'showtime': order.showtime,
        'seats': seats,
        'seats_summary': order.seats_summary,
        'tickets_summary': order.tickets_summary,
        'foods_summary': order.foods_summary,
        'payment_method': order.payment_method,
        'payment_method_display': order.get_payment_method_display(),
        'payer_name': order.payer_name,
        'total_amount': f'{order.total_amount:.2f}',
        'is_checked_in': order.is_checked_in,
        'checked_in_at': order.checked_in_at.isoformat() if order.checked_in_at else None,
        'created_at': order.created_at.isoformat(),
    }
