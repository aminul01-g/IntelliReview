"""Shared rate limiter.

Kept in its own module so both the app (middleware/exception handler) and the
route modules can decorate endpoints without importing `main` (which would be
circular).
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

# Brute-force / cost-abuse sensitive endpoints.
AUTH_RATE_LIMIT = "10/minute"
ANALYSIS_RATE_LIMIT = "20/minute"
