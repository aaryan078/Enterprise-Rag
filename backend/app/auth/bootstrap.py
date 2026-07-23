import logging
import os
import secrets

from app.auth.db import SessionLocal
from app.auth.models import User
from app.auth.security import hash_password
from app.constants import ADMIN_ROLE

logger = logging.getLogger(__name__)


def bootstrap_admin() -> None:
    """Create a first admin account if the user table is empty, so there's always a way in."""
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            return

        username = os.getenv("ADMIN_USERNAME", "admin")
        password = os.getenv("ADMIN_PASSWORD")
        generated = password is None
        if generated:
            password = secrets.token_urlsafe(12)

        db.add(User(username=username, hashed_password=hash_password(password), role=ADMIN_ROLE))
        db.commit()

        if generated:
            logger.warning(
                "No users existed; created bootstrap admin '%s' with generated password: %s "
                "(set ADMIN_PASSWORD in .env to control this instead).",
                username,
                password,
            )
    finally:
        db.close()
