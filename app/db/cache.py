import os
import time
import pickle
import redis


CACHE_TTL = 600
_memory_cache = {}

REDIS_ENABLED = os.getenv("REDIS_ENABLED", "false").lower() == "true"

r = None
if REDIS_ENABLED:
    r = redis.Redis(
        host=os.getenv("REDIS_HOST", "idea-room-upbeat-50342.db.redis.io"),
        port=int(os.getenv("REDIS_PORT", "18329")),
        decode_responses=False,
        username=os.getenv("REDIS_USERNAME", "default"),
        password=os.getenv("REDIS_PASSWORD", ""),
        socket_connect_timeout=2,
        socket_timeout=2,
        retry_on_timeout=False
    )


def _get_memory_obj(base, login):
    cache_key = (base, login)
    cached = _memory_cache.get(cache_key)

    if cached is None:
        return None

    obj, expires_at = cached
    if time.monotonic() >= expires_at:
        _memory_cache.pop(cache_key, None)
        return None

    return obj


def save_obj_by_login(base, login, obj):
    cache_key = (base, login)
    _memory_cache[cache_key] = (obj, time.monotonic() + CACHE_TTL)

    if r is None:
        return

    serialized = pickle.dumps(obj)
    try:
        r.hset(f"{base}:1", login, serialized)
        r.hexpire(f"{base}:1", CACHE_TTL, login)
    except redis.exceptions.RedisError:
        pass


def get_obj_by_login(base, login):
    if r is not None:
        try:
            obj = r.hget(f"{base}:1", login)
        except redis.exceptions.RedisError:
            return _get_memory_obj(base, login)

        if obj is not None:
            try:
                return pickle.loads(obj)
            except (pickle.PickleError, TypeError, EOFError):
                return _get_memory_obj(base, login)

    return _get_memory_obj(base, login)


def del_obj_by_login(base, login):
    _memory_cache.pop((base, login), None)

    if r is None:
        return

    try:
        r.hdel(f"{base}:1", login)
    except redis.exceptions.RedisError:
        pass


if __name__ == '__main__':
    save_obj_by_login('test', 'default', type(123))
    print(get_obj_by_login('test', 'default'))
