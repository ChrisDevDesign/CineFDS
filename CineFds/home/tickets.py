import re
from urllib.parse import urlparse

from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.urls import reverse
import segno

TICKET_SALT = 'cinefds.ticket.v1'
TICKET_SEP = '.'


def _get_signer():
    return TimestampSigner(salt=TICKET_SALT, sep=TICKET_SEP)


def build_ticket_token(order):
    payload = f'{order.code}:{order.uid.hex[:12]}'
    return _get_signer().sign(payload)


def verify_ticket_token(raw_token):
    """Verifica assinatura HMAC e retorna (code, uid_prefix) ou levanta BadSignature/SignatureExpired."""
    token = extract_ticket_token(raw_token)
    if not token:
        raise BadSignature('Token vazio.')
    max_age = getattr(settings, 'TICKET_TOKEN_MAX_AGE', None)
    unsigned = _get_signer().unsign(token, max_age=max_age)
    if ':' not in unsigned:
        raise BadSignature('Payload inválido.')
    code, uid_prefix = unsigned.split(':', 1)
    if not code or len(uid_prefix) < 8:
        raise BadSignature('Payload incompleto.')
    return code, uid_prefix


def extract_ticket_token(raw_input):
    """Aceita token puro ou URL completa /validar-ingresso/<token>/."""
    text = (raw_input or '').strip()
    if not text:
        return ''
    if text.startswith('http://') or text.startswith('https://') or '/validar-ingresso/' in text:
        parsed = urlparse(text)
        path = parsed.path or text
        match = re.search(r'/validar-ingresso/([^/?#]+)', path)
        if match:
            return match.group(1).strip()
    return text.strip('/')


def build_ticket_validation_url(request, order):
    token = build_ticket_token(order)
    rel_url = reverse('validar_ingresso_token', args=[token])
    if request is not None:
        return request.build_absolute_uri(rel_url)
    return rel_url


def render_ticket_qr_svg(payload):
    """Gera QR Code SVG 100% offline e compatível com CSP script-src/style-src rígida."""
    qr = segno.make(payload, error='m')
    svg = qr.svg_inline(
        scale=4,
        border=2,
        dark='#000000',
        light='#ffffff',
        svgclass='ticket-qr-svg',
    )
    return svg
