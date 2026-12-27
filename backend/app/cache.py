from __future__ import annotations

from typing import Any

import redis

from app.config import get_settings


class Cache:
    def __init__(self) -> None:
        settings = get_settings()
        self._fallback: dict[str, str] = {}
        try:
            self._redis = redis.Redis.from_url(settings.redis_url, decode_responses=True)
            self._redis.ping()
        except redis.RedisError:
            self._redis = None

    def get(self, key: str) -> str | None:
        if self._redis:
            try:
                return self._redis.get(key)
            except redis.RedisError:
                pass
        return self._fallback.get(key)

    def set(self, key: str, value: str, ttl: int = 300) -> None:
        if self._redis:
            try:
                self._redis.setex(key, ttl, value)
                return
            except redis.RedisError:
                pass
        self._fallback[key] = value


cache = Cache()
