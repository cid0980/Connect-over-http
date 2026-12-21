#!/usr/bin/env python3
"""Sign the Firebase CLI in on a remote or headless machine, then run one command with that sign-in.

Example:
  python3 scripts/firebase_remote_login.py --expected-email you@example.com -- firebase projects:list

It runs `firebase login --no-localhost` and passes Google's one-time authorization code to that prompt.
The code is typed (hidden) in this terminal, or pasted into a one-time web page served by this script.
It is never printed or saved. The credentials go into a private temporary directory that only the
command and its children use; when the command ends, the script signs out and deletes the directory.
To keep the sign-in for longer, make the command one that keeps running, such as a shell.
"""
import argparse
import fcntl
import html
import http.server
import os
import pty
import re
import secrets
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
import urllib.parse

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\x1b[=>]|\r")
QUESTION = re.compile(r"\? ([^?\n]+\?) \((?:Y/n|y/N)\)")
CODE = re.compile(r"[A-Za-z0-9/_.~%=+-]{10,2000}")
LINK = re.compile(r"https://auth\.firebase\.tools/login\S+|https://accounts\.google\.com/o/oauth2/\S+")


class Login:
    """`firebase login --no-localhost` running in a pseudo-terminal."""

    def __init__(self, cli, env):
        self.state = "starting"  # starting, waiting, submitted, ok, failed
        self.url = self.session = self.email = None
        self.text = ""
        self.answered = set()
        self.lock = threading.Lock()
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            try:
                # The CLI writes debug logs where it runs, so it runs in the temporary directory.
                os.chdir(env["XDG_CONFIG_HOME"])
                os.execve(cli, [cli, "login", "--no-localhost"], env)
            finally:
                os._exit(127)
        # A wide terminal keeps the sign-in link on one line.
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 2000, 0, 0))

    def read(self):
        """Takes in what the CLI printed and answers its yes/no questions with no."""
        try:
            data = os.read(self.fd, 4096)
        except OSError:
            data = b""
        if not data:
            if self.state != "ok":
                self.state = "failed"
            return
        self.text += ANSI.sub("", data.decode("utf-8", "replace"))
        if "authorization code" not in self.text:
            for question in QUESTION.findall(self.text):
                # The terminal redraws prompts, so each question is answered once.
                if question not in self.answered:
                    self.answered.add(question)
                    time.sleep(0.5)
                    os.write(self.fd, b"n\r")
        link = LINK.search(self.text)
        if link and not self.url:
            self.url = link.group(0)
            session = re.search(r"session ID[^\n]*\n\s*([A-Z0-9]{4,8})\b", self.text)
            self.session = session.group(1) if session else None
        if self.state == "starting" and self.url and "authorization code" in self.text.lower():
            self.state = "waiting"
        success = re.search(r"Success! Logged in as (\S+)", self.text)
        if success:
            self.email = success.group(1).rstrip(".")
            self.state = "ok"
        elif self.state == "submitted" and re.search(r"\bError:|Unable to authenticate", self.text):
            self.state = "failed"

    def submit(self, code):
        code = code.strip()
        with self.lock:
            if self.state != "waiting" or not CODE.fullmatch(code):
                return False
            self.state = "submitted"
            os.write(self.fd, code.encode() + b"\r")
            return True

    def close(self):
        try:
            os.kill(self.pid, signal.SIGTERM)
            os.waitpid(self.pid, 0)
        except (ProcessLookupError, ChildProcessError):
            pass


def serve_code_page(login, host, port):
    path = "/" + secrets.token_urlsafe(18)

    def body():
        if login.state == "ok":
            return "<h2>Signed in</h2><p>You can close this page.</p>"
        if login.state != "waiting":
            return "<h2>One moment</h2><p>Reload to see whether the sign-in finished.</p>"
        session = f"<p>Google shows a session ID. It should be <code>{html.escape(login.session)}</code>.</p>" if login.session else ""
        return (
            "<h2>Firebase CLI sign-in</h2>"
            f'<p>1. <a href="{html.escape(login.url)}" target="_blank" rel="noopener noreferrer">Open Google sign-in</a> '
            "and choose your account. This gives the Firebase CLI access to your Firebase and Google Cloud projects.</p>"
            f"{session}<p>2. Paste the authorization code here.</p>"
            '<form method="post" autocomplete="off"><input type="password" name="code" required autocomplete="off"> '
            "<button>Finish sign-in</button></form>"
        )

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, content):
            page = (
                '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                '<meta name="robots" content="noindex"><title>Firebase sign-in</title>'
                "<style>body{font:16px/1.5 system-ui;max-width:460px;margin:auto;padding:20px}"
                "input,button{font:inherit;padding:10px}input{width:100%;box-sizing:border-box;margin-bottom:8px}</style>"
                + content
            ).encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(page)

        def do_GET(self):
            if self.path != path:
                return self.reply(404, "<p>Nothing here.</p>")
            self.reply(200, body())

        def do_POST(self):
            if self.path != path:
                return self.reply(404, "<p>Nothing here.</p>")
            length = min(int(self.headers.get("Content-Length") or 0), 8192)
            form = urllib.parse.parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
            login.submit(form.get("code", [""])[0])
            for _ in range(60):
                if login.state in ("ok", "failed"):
                    break
                time.sleep(0.5)
            self.reply(200, body())

    server = http.server.ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://{host}:{server.server_address[1]}{path}"


def sign_in(cli, env, args):
    login = Login(cli, env)
    server = None
    terminal = sys.stdin.isatty()
    saved = termios.tcgetattr(sys.stdin) if terminal else None
    try:
        server, page = serve_code_page(login, args.host, args.port)
        announced = False
        deadline = time.monotonic() + args.timeout
        while login.state not in ("ok", "failed") and time.monotonic() < deadline:
            watch = [login.fd] + ([sys.stdin] if terminal and login.state == "waiting" else [])
            ready = select.select(watch, [], [], 0.5)[0]
            if login.fd in ready:
                login.read()
            if sys.stdin in ready and not login.submit(sys.stdin.readline()):
                print("That doesn't look like a code. Paste it again.", file=sys.stderr, flush=True)
            if login.state == "waiting" and not announced:
                announced = True
                print(f"Open this link and sign in:\n  {login.url}")
                if login.session:
                    print(f"Google shows a session ID. It should be {login.session}.")
                print(f"Then give the authorization code at {page}")
                if terminal:
                    hidden = termios.tcgetattr(sys.stdin)
                    hidden[3] &= ~termios.ECHO
                    termios.tcsetattr(sys.stdin, termios.TCSANOW, hidden)
                    print("or paste it here (it is not shown) and press Enter.")
                sys.stdout.flush()
        return login.email if login.state == "ok" else None
    finally:
        if saved:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, saved)
        if server:
            server.shutdown()
        login.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--expected-email", help="stop unless this account signs in")
    parser.add_argument("--firebase", default="firebase", help="the Firebase CLI (default: firebase on PATH)")
    parser.add_argument("--host", default="127.0.0.1", help="where the code page listens (default: this machine only)")
    parser.add_argument("--port", type=int, default=8799, help="code page port; 0 picks a free one")
    parser.add_argument("--timeout", type=int, default=900, help="seconds to wait for the sign-in")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- COMMAND [ARGS...]")
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("give a command after --")
    cli = shutil.which(args.firebase)
    if not cli:
        parser.error(f"Firebase CLI not found: {args.firebase} (install it with: npm install -g firebase-tools)")

    home = tempfile.mkdtemp(prefix="firebase-login-", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    env = {k: v for k, v in os.environ.items() if k not in ("FIREBASE_TOKEN", "GOOGLE_APPLICATION_CREDENTIALS")}
    env["XDG_CONFIG_HOME"] = home
    env["PATH"] = os.path.dirname(os.path.abspath(cli)) + os.pathsep + env.get("PATH", "")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    email = None
    try:
        email = sign_in(os.path.abspath(cli), env, args)
        if not email:
            print("Sign-in did not complete.", file=sys.stderr)
            return 1
        if args.expected_email and email.lower() != args.expected_email.lower():
            print(f"Signed in as {email}, expected {args.expected_email}. Signing out.", file=sys.stderr)
            return 1
        print(f"Signed in as {email}.", flush=True)
        return subprocess.call(command, env=env)
    finally:
        if email:
            subprocess.run([cli, "logout", "--non-interactive"], env=env, cwd=home, capture_output=True, timeout=60, check=False)
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
