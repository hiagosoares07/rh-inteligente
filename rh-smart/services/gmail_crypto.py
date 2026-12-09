import base64
import hashlib

from cryptography.fernet import Fernet
from django.conf import settings


def _fernet():
    key = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_token(value):
    if not value:
        return ""
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_token(value):
    if not value:
        return ""
    return _fernet().decrypt(value.encode("utf-8")).decode("utf-8")
