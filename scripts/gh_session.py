#!/usr/bin/env python3
"""
RAM-only GitHub session broker for headless AI agent environments.

Authenticates ONCE via GitHub's official OAuth device flow, keeps the token
strictly in process RAM (never written to disk, logs, or URLs), and serves
push requests over a local Unix socket (mode 0600) until stopped.

Usage:
  Start broker:   python3 scripts/gh_session.py <github-username> [socket-path]
  Push via sock:  echo '{"op":"push","dir":"/path/to/repo","branch":"main"}' | nc -U /tmp/gh_session.sock
  Stop broker:    echo '{"op":"stop"}' | nc -U /tmp/gh_session.sock
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

CLIENT_ID = "178c6fc778ccc68e1d6a"  # GitHub CLI public OAuth device-flow client ID
DEFAULT_SOCK = "/tmp/gh_session.sock"


def post_form(url, data):
    req = urllib.request.Request(
        url,
        data=urllib.parse.urlencode(data).encode(),
        headers={"Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def device_login():
    dc = post_form("https://github.com/login/device/code", {"client_id": CLIENT_ID, "scope": "repo workflow"})
    print(f"Open: {dc['verification_uri']}", flush=True)
    print(f"Code: {dc['user_code']}", flush=True)
    interval = int(dc.get("interval", 5))
    expires = time.time() + int(dc.get("expires_in", 900))
    while time.time() < expires:
        time.sleep(interval)
        tok = post_form(
            "https://github.com/login/oauth/access_token",
            {
                "client_id": CLIENT_ID,
                "device_code": dc["device_code"],
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            },
        )
        if tok.get("access_token"):
            return tok["access_token"]
        err = tok.get("error", "")
        if err == "slow_down":
            interval += 5
        elif err not in ("authorization_pending", ""):
            raise RuntimeError(f"Device flow failed: {err}")
    raise TimeoutError("Device flow expired")


def run_git_push(token, user, repo_dir, branch):
    fd, askpass = tempfile.mkstemp(prefix="gh_ap_", suffix=".sh")
    try:
        os.write(fd, b"#!/bin/sh\ncase \"$1\" in\n  *Username*) echo \"$GH_USER\" ;;\n  *) echo \"$GH_TOKEN\" ;;\nesac\n")
        os.close(fd)
        os.chmod(askpass, 0o700)
        env = os.environ.copy()
        env.update({"GH_USER": user, "GH_TOKEN": token, "GIT_ASKPASS": askpass, "GIT_TERMINAL_PROMPT": "0"})
        p = subprocess.run(
            ["git", "-C", repo_dir, "push", "origin", branch],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        return {"rc": p.returncode, "msg": (p.stdout + p.stderr).strip()}
    finally:
        try:
            os.unlink(askpass)
        except OSError:
            pass


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Usage: gh_session.py <github-username> [socket-path]")
    user = sys.argv[1]
    sock_path = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_SOCK
    token = device_login()
    print("AUTHENTICATED (token held in RAM only)", flush=True)

    if os.path.exists(sock_path):
        os.unlink(sock_path)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(sock_path)
    os.chmod(sock_path, 0o600)
    srv.listen(5)
    print(f"LISTENING ON {sock_path}", flush=True)

    try:
        while True:
            conn, _ = srv.accept()
            with conn:
                raw = conn.recv(65536).decode("utf-8", "ignore").strip()
                try:
                    req = json.loads(raw)
                    op = req.get("op")
                    if op == "stop":
                        conn.sendall(json.dumps({"rc": 0, "msg": "stopped"}).encode())
                        break
                    elif op == "push":
                        res = run_git_push(token, user, req["dir"], req.get("branch", "main"))
                        conn.sendall(json.dumps(res).encode())
                    else:
                        conn.sendall(json.dumps({"rc": 1, "msg": f"unknown op: {op}"}).encode())
                except Exception as e:
                    conn.sendall(json.dumps({"rc": 1, "msg": str(e)}).encode())
    finally:
        srv.close()
        try:
            os.unlink(sock_path)
        except OSError:
            pass


if __name__ == "__main__":
    main()
