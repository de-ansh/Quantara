"""Invite-only sign-up: a valid code works once; without one, nobody can register."""

import pytest
from redis.asyncio import Redis

from app.core.config import settings
from app.services.invites import create_invite


@pytest.mark.asyncio
async def test_sign_up_needs_an_unused_invite(client, monkeypatch):
    monkeypatch.setattr(settings, "invite_only", True)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    code = await create_invite(redis, days=1, note="example friend")
    await redis.aclose()

    async def register(email, invite=None):
        return await client.post("/api/v1/auth/register",
                                  json={"email": email, "password": "Example-pass-123", "invite": invite})

    assert (await register("nobody@example.com")).status_code == 403
    assert (await register("nobody@example.com", "made-up-code")).status_code == 403
    taken = await register("test@quantara.com", code)  # already a user: the invite is not used up
    assert taken.status_code == 400
    ok = await register("friend@example.com", code)
    assert ok.status_code == 201 and ok.json()["access_token"]
    again = await register("someone-else@example.com", code)
    assert again.status_code == 403 and "invitation" in again.json()["detail"]


@pytest.mark.asyncio
async def test_open_sign_up_ignores_invites(client):
    resp = await client.post("/api/v1/auth/register", json={"email": "open@example.com", "password": "Example-pass-123"})
    assert resp.status_code == 201
