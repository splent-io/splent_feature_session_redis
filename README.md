# splent_feature_session_redis

Server-side sessions in Redis for SPLENT products, through Flask-Session
(config archetype). It is one of the session backends a product picks from;
`splent_feature_session_filesystem` is the other. It requires
`splent_feature_redis`, which provides the Redis service and `REDIS_URL`.

## What it does

When the app starts it sets Flask-Session to keep sessions in Redis:

- `SESSION_TYPE = "redis"` and `SESSION_REDIS`, a client for `REDIS_URL`.
- `SESSION_PERMANENT = False`, so a session ends with the browser unless a
  feature asks for more.
- `SESSION_KEY_PREFIX = "<product>:"` and `SESSION_COOKIE_NAME =
  "<product>_session"`, taken from `SPLENT_APP`. Two products served from the
  same host share cookies and may share one Redis, and the prefix and the
  cookie name keep their sessions apart.

## Configuration

| Env var | Default | Purpose |
| --- | --- | --- |
| `REDIS_URL` | from `splent_feature_redis`, else `redis://redis:6379` | Where the sessions are stored. |
| `SPLENT_APP` | the app's package name | Product name used in the key prefix and the cookie name. |

## Tests

```bash
splent feature:test splent_feature_session_redis
```
