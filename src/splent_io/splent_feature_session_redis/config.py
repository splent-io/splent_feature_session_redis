"""
Redis-backed session configuration.

Configures Flask-Session to use Redis as the session store.
Requires splent_feature_redis, which loads first and puts in app.config the
URL of its sessions database (REDIS_SESSION_URL), with the server's password
already in it.
"""

import os
import redis


def session_url(config) -> str:
    """Where the sessions live, as splent_feature_redis states it.

    REDIS_SESSION_URL is the server on its own sessions database.
    REDIS_URL alone is what a splent_feature_redis from before the split
    databases provides. Neither means splent_feature_redis did not load, and
    a guessed default would only move the failure to the first request.
    """
    url = config.get("REDIS_SESSION_URL") or config.get("REDIS_URL")
    if not url:
        raise RuntimeError(
            "No REDIS_SESSION_URL or REDIS_URL in the app's configuration. "
            "splent_feature_session_redis keeps sessions in the Redis that "
            "splent_feature_redis configures, so add that feature to the "
            "product."
        )
    return url


def inject_config(app):
    # Isolate sessions per product. Two products served from the same host
    # (e.g. localhost on different ports) share cookies, and a shared Redis
    # store would otherwise mix their sessions. A per-product key prefix and
    # cookie name keep them fully separate.
    product = os.getenv("SPLENT_APP") or app.import_name.split(".")[0]

    app.config.update(
        {
            "SESSION_TYPE": "redis",
            "SESSION_PERMANENT": False,
            "SESSION_REDIS": redis.from_url(session_url(app.config)),
            "SESSION_KEY_PREFIX": f"{product}:",
            "SESSION_COOKIE_NAME": f"{product}_session",
        }
    )
