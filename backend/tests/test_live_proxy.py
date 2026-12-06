"""Verify actual nginx ingress and the backend's trusted peer boundary."""

import hashlib
import os
import shutil
import subprocess
from collections import Counter
from uuid import uuid4

import pytest
from httpx import Client
from redis import Redis

from app.core.config import get_settings

PROJECT = os.environ.get("HT_PROXY_PROJECT")
pytestmark = pytest.mark.skipif(not PROJECT, reason="requires the isolated Compose project")

CONTAINER_REQUEST = """
import json, sys, urllib.request, urllib.error
target, username, forwarded = sys.argv[1:]
request = urllib.request.Request(
    target, data=json.dumps({"username": username, "password": "synthetic"}).encode(),
    headers={"Content-Type": "application/json", "X-Homelab-Request": "1",
             "X-Forwarded-For": forwarded},
)
try:
    urllib.request.urlopen(request, timeout=5)
except urllib.error.HTTPError as error:
    print(error.code)
"""


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def test_nginx_clients_nat_spoofing_and_direct_backend() -> None:
    docker = shutil.which("docker")
    assert docker is not None and PROJECT is not None
    with Redis.from_url(get_settings().valkey_url, decode_responses=True) as redis:

        def peers() -> Counter[str]:
            return Counter(
                {
                    key: int(redis.get(key) or 0)
                    for key in redis.scan_iter(match="ht:auth:login:peer:*")
                }
            )

        def inside(target: str, username: str, forwarded: str) -> None:
            result = subprocess.run(  # noqa: S603
                [
                    docker,
                    "compose",
                    "-p",
                    PROJECT,
                    "exec",
                    "-T",
                    "backend",
                    "python",
                    "-c",
                    CONTAINER_REQUEST,
                    target,
                    username,
                    forwarded,
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert result.stdout.strip() == "401"

        start = peers()
        shared_user = f"test-{uuid4().hex[:16]}"
        another_user = f"test-{uuid4().hex[:16]}"
        fake = "192.0.2.10"
        with Client(base_url=os.environ.get("FRONTEND_URL", "http://127.0.0.1:5173")) as client:
            for username, supplied in ((shared_user, fake), (another_user, "192.0.2.11")):
                response = client.post(
                    "/api/v1/auth/login",
                    json={"username": username, "password": "synthetic"},
                    headers={
                        "X-Homelab-Request": "1",
                        "X-Forwarded-For": supplied,
                        "Forwarded": f"for={supplied}",
                        "X-Real-IP": supplied,
                    },
                )
                assert response.status_code == 401
        nat = peers() - start
        # The two users share the address budget, but maintain independent identity buckets.
        assert list(nat.values()) == [2]
        inside("http://frontend/api/v1/auth/login", shared_user, fake)
        proxied = peers() - start
        assert sorted(proxied.values()) == [1, 2]
        inside("http://127.0.0.1:8000/api/v1/auth/login", shared_user, fake)
        direct = peers() - proxied - start
        assert direct == {f"ht:auth:login:peer:{digest('127.0.0.1')}": 1}
        assert redis.get(f"ht:auth:login:identity:{digest(shared_user)}") == "3"
        assert redis.get(f"ht:auth:login:identity:{digest(another_user)}") == "1"
        for supplied in (fake, "192.0.2.11"):
            assert not redis.exists(f"ht:auth:login:peer:{digest(supplied)}")
