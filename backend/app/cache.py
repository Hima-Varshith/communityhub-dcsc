"""Best-effort listing metadata cache. Capacity always comes from PostgreSQL."""

import json
import logging
import os
from functools import lru_cache

import redis
from fastapi.encoders import jsonable_encoder

logger = logging.getLogger(__name__)


@lru_cache(maxsize=4)
def client(url: str) -> redis.Redis:
    return redis.Redis.from_url(url, socket_connect_timeout=0.2, socket_timeout=0.2)


def _key(name: str) -> str:
    return f"{os.getenv('CACHE_NAMESPACE', 'communityhub')}:listing:v1:{name}"


def _active() -> bool:
    return os.getenv("CACHE_ENABLED", "1") == "1" and bool(os.getenv("REDIS_URL"))


def get(name: str):
    if not _active():
        return None
    try:
        value = client(os.environ["REDIS_URL"]).get(_key(name))
        return json.loads(value) if value is not None else None
    except (redis.RedisError, ValueError):
        logger.warning("Listing cache read failed; using PostgreSQL", exc_info=True)
        return None


def put(name: str, value) -> None:
    if not _active():
        return
    try:
        ttl = max(1, int(os.getenv("LISTING_CACHE_TTL_SECONDS", "30")))
        client(os.environ["REDIS_URL"]).setex(_key(name), ttl, json.dumps(jsonable_encoder(value)))
    except (redis.RedisError, ValueError):
        logger.warning("Listing cache write failed; using PostgreSQL", exc_info=True)


def invalidate_collections() -> None:
    if not _active():
        return
    names = ("all", "ITEM", "SERVICE", "ACTIVITY")
    try:
        client(os.environ["REDIS_URL"]).delete(*(_key(name) for name in names))
    except redis.RedisError:
        logger.warning("Listing cache invalidation failed; TTL will expire", exc_info=True)


def invalidate_listing(listing_id: int) -> None:
    if not _active():
        return
    try:
        client(os.environ["REDIS_URL"]).delete(_key(str(listing_id)))
    except redis.RedisError:
        logger.warning("Listing cache invalidation failed; TTL will expire", exc_info=True)
