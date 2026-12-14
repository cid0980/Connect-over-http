#!/usr/bin/env python3
"""Run one child command with a GitHub device-flow token in its environment.

Example:
  python3 scripts/github_device_flow.py --expected-login cid0980 -- gh api user --jq .login

The token is never printed or written to disk by this script. It exists in
process memory and is passed to the child command through GH_TOKEN.
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

CLIENT_ID = "178c6fc778ccc68e1d6a"  # Public GitHub CLI OAuth client ID.
DEVICE_URL = "https://github.com/login/device/code"
TOKEN_URL = "https://github.com/login/oauth/access_token"
API_USER_URL = "https://api.github.com/user"
GRANT_TYPE = "urn:ietf:params:oauth:grant-type:device_code"


def request_json(url, form=None, token=None, timeout=20):
    data = urllib.parse.urlencode(form).encode() if form is not None else None
    headers = {"Accept": "application/json", "User-Agent": "connect-over-http-example"}
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if token is not None:
        headers["Authorization"] = "Bearer " + token
        headers["X-GitHub-Api-Version"] = "2022-11-28"
    req = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method="POST" if form is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status, json.loads(response.read().decode("utf-8")), None
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except Exception:
            body = {}
        return exc.code, body, None
    except Exception as exc:
        return None, None, type(exc).__name__


def fail(message):
    print(message, file=sys.stderr)
    raise SystemExit(1)


def main():
    if "--" not in sys.argv:
        fail("Usage: github_device_flow.py --expected-login USER -- COMMAND [ARGS...]")
    separator = sys.argv.index("--")
    options = sys.argv[1:separator]
    command = sys.argv[separator + 1 :]
    if not command:
        fail("Provide a command after --")
    if len(options) != 2 or options[0] != "--expected-login":
        fail("Provide --expected-login USER before --")
    expected_login = options[1]

    status, payload, network_error = request_json(
        DEVICE_URL,
        {"client_id": CLIENT_ID, "scope": "repo workflow"},
    )
    if network_error or not payload or "device_code" not in payload:
        fail("Could not start device flow: " + (network_error or str(payload.get("error", "unexpected response"))))

    device_code = payload["device_code"]
    interval = max(1, int(payload.get("interval", 5)))
    expires_at = time.monotonic() + int(payload.get("expires_in", 900))
    print(payload.get("verification_uri", "https://github.com/login/device"), flush=True)
    print(payload["user_code"], flush=True)

    access_token = None
    network_failures = 0
    while time.monotonic() < expires_at:
        time.sleep(interval)
        status, response, network_error = request_json(
            TOKEN_URL,
            {"client_id": CLIENT_ID, "device_code": device_code, "grant_type": GRANT_TYPE},
        )
        if network_error or status is None:
            network_failures += 1
            if network_failures >= 8:
                fail("Stopped after 8 token-endpoint network failures")
            time.sleep(5)
            continue
        network_failures = 0
        response = response or {}
        if response.get("access_token"):
            access_token = response["access_token"]
            break
        error = response.get("error")
        if error == "authorization_pending":
            continue
        if error == "slow_down":
            interval += 5
            continue
        if error in ("expired_token", "access_denied"):
            fail("Device flow stopped: " + error)
        if error:
            fail("Token exchange failed: " + error)
        fail("Unexpected token-endpoint response")

    if not access_token:
        fail("Device code expired")

    status, user, network_error = request_json(API_USER_URL, token=access_token)
    if network_error or status != 200:
        access_token = None
        fail("Could not verify GitHub identity")
    login = user.get("login") if isinstance(user, dict) else None
    if login != expected_login:
        access_token = None
        fail("Signed-in account did not match --expected-login; token discarded")
    print("Verified GitHub account: " + login, flush=True)

    env = os.environ.copy()
    env.pop("GITHUB_TOKEN", None)
    env.pop("GH_ENTERPRISE_TOKEN", None)
    env["GH_TOKEN"] = access_token
    try:
        result = subprocess.run(command, env=env, check=False)
    finally:
        access_token = None
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
