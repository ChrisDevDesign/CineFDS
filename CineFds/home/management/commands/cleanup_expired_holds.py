from django.core.management.base import BaseCommand

from home.services.reservations import cleanup_expired_holds


class Command(BaseCommand):
    help = 'Remove reservas temporárias de poltronas (SeatHold) que já expiraram.'

    def handle(self, *args, **options):
        removed = cleanup_expired_holds()
        self.stdout.write(
            self.style.SUCCESS(f'{removed} reserva(s) temporária(s) expirada(s) removida(s).')
        )
