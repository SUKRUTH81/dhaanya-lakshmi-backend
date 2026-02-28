import base64
import hashlib
import hmac
import json
import time

from django.conf import settings
from rest_framework import authentication
from rest_framework import exceptions

from farming.models import LicenseKey


class LicensePrincipal:
    def __init__(self, android_id: str, license_key: str) -> None:
        self.android_id = android_id
        self.license_key = license_key
        self.is_authenticated = True


def generate_license_token(android_id: str, license_key: str, expires_at_epoch: int) -> str:
    payload = {
        "android_id": android_id,
        "license_key": license_key,
        "exp": expires_at_epoch,
    }
    encoded_payload = _urlsafe_b64_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = _sign(encoded_payload)
    return f"{encoded_payload}.{signature}"


def decode_license_token(token: str) -> dict | None:
    try:
        encoded_payload, signature = token.split(".", 1)
    except ValueError:
        return None

    expected = _sign(encoded_payload)
    if not hmac.compare_digest(signature, expected):
        return None

    try:
        payload_raw = _urlsafe_b64_decode(encoded_payload)
        payload = json.loads(payload_raw.decode("utf-8"))
    except Exception:
        return None

    if payload.get("exp", 0) < int(time.time()):
        return None

    return payload


class LicenseTokenAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        auth_header = authentication.get_authorization_header(request).decode("utf-8")
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise exceptions.AuthenticationFailed("Invalid authorization header")

        token = parts[1]
        payload = decode_license_token(token)
        if not payload:
            raise exceptions.AuthenticationFailed("Invalid or expired token")

        android_id = payload.get("android_id", "")
        license_key_value = payload.get("license_key", "")
        if not android_id or not license_key_value:
            raise exceptions.AuthenticationFailed("Malformed token")

        license_key = LicenseKey.objects.filter(
            key=license_key_value,
            is_active=True,
        ).first()
        if not license_key:
            raise exceptions.AuthenticationFailed("License key inactive")

        if license_key.bound_android_id and license_key.bound_android_id != android_id:
            raise exceptions.AuthenticationFailed("License not valid for this device")

        if not license_key.bound_android_id:
            license_key.bound_android_id = android_id
            license_key.save(update_fields=["bound_android_id"])

        principal = LicensePrincipal(android_id=android_id, license_key=license_key_value)
        return principal, payload


def _urlsafe_b64_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("utf-8").rstrip("=")


def _urlsafe_b64_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _sign(encoded_payload: str) -> str:
    secret = settings.LICENSE_HMAC_SECRET.encode("utf-8")
    return hmac.new(secret, encoded_payload.encode("utf-8"), hashlib.sha256).hexdigest()
