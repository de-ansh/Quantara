"""Invite-only sign-up: single-use codes kept in Redis for a few days.

Create one on the server (`quantara-invite` there wraps this; see DEPLOY.md):
    docker compose -f docker-compose.yml -f docker-compose.prod.yml exec backend /app/.venv/bin/python -m app.services.invites
It prints a /register?invite=... link for whoever should get an account.
"""

import argparse
import asyncio
import hashlib
import secrets

from redis.asyncio import Redis

from app.core.config import settings

DEFAULT_DAYS = 7


def _key(code: str) -> str:
    return f"invite:{hashlib.sha256(code.encode()).hexdigest()}"  # Redis holds no usable code


async def create_invite(redis: Redis, days: int = DEFAULT_DAYS, note: str = "") -> str:
    code = secrets.token_urlsafe(18)
    await redis.set(_key(code), note or "-", ex=days * 86400)
    return code


async def take_invite(redis: Redis, code: str) -> bool:
    """Use up an invite: true once per valid code, never again."""
    return bool(code) and await redis.getdel(_key(code)) is not None


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Create a single-use sign-up invite link")
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS, help="how long the link works (default 7)")
    parser.add_argument("--note", default="", help="who it is for, for your own reference")
    args = parser.parse_args()
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        code = await create_invite(redis, args.days, args.note)
    finally:
        await redis.aclose()
    print(f"{settings.frontend_url.rstrip('/')}/register?invite={code}")
    print(f"Works once, for {args.days} day{'' if args.days == 1 else 's'}.")


if __name__ == "__main__":
    asyncio.run(_main())
