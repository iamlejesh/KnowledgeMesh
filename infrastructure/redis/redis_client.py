
import os
import redis
from dotenv import load_dotenv

load_dotenv()


def get_redis_client():
    redis_url = os.getenv("REDIS_URL")

    if not redis_url:
        raise ValueError("REDIS_URL is missing from environment")

    return redis.from_url(
        redis_url,
        decode_responses=True,
        socket_connect_timeout=10,
        socket_timeout=10,
        health_check_interval=30
    )


import json


def set_cache(key, value, expiration=3600):
    client = get_redis_client()

    client.set(
        key,
        json.dumps(value),
        ex=expiration
    )


def get_cache(key):
    client = get_redis_client()

    value = client.get(key)

    if value is None:
        return None

    return json.loads(value)


def delete_cache(key):
    client = get_redis_client()
    return client.delete(key)
