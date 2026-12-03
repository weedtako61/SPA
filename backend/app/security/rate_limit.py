"""Shared SlowAPI rate limiter for public API and admin login."""

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.security.dependencies import login_rate_key

limiter = Limiter(key_func=get_remote_address, default_limits=[])
login_limiter_key = login_rate_key
