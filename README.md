# Connect-over-HTTP

A small, provider-specific playbook for user-approved CLI authentication from remote or headless AI-agent environments.

## Important: there is no universal login

An AI agent cannot sign in to every website with one shared OAuth flow. Each provider and CLI has its own supported authentication flow, permissions, and policy. Use the provider's official CLI or documented OAuth flow. If a provider does not support a safe headless flow, stop and ask the user to complete its official sign-in locally.

## Supported examples

| Provider | Interactive / remote CLI path | Headless automation |
| --- | --- | --- |
| GitHub | GitHub CLI device flow (`gh auth login --web`) or the example script in `scripts/` | Use a least-privilege token in `GH_TOKEN` for one process; never commit it |
| Firebase | `firebase login`; on a remote machine without localhost access, use `firebase login --no-localhost` or `scripts/firebase_remote_login.py` | Firebase recommends Application Default Credentials (ADC). `FIREBASE_TOKEN` / `firebase login:ci` is legacy and less secure |
| Vercel | `vercel login`, then verify with `vercel whoami` | Use `VERCEL_TOKEN` in the child process environment; prefer project-scoped tokens |
| Hostinger | `hostinger auth login`, then verify with `hostinger auth status` | Use `HOSTINGER_API_TOKEN` in the child process environment; never commit it |

Provider-specific instructions: [GitHub](docs/providers/github.md), [Firebase](docs/providers/firebase.md), [Vercel](docs/providers/vercel.md), and [Hostinger](docs/providers/hostinger.md).

Firebase references: [CLI authentication and CI guidance](https://firebase.google.com/docs/cli).

## GitHub device-flow example

The example requests `repo workflow` authorization, shows a one-time code, polls GitHub's token endpoint, verifies the signed-in account, and passes the access token only as `GH_TOKEN` to a child command. It does not print or write the access token.

```sh
python3 scripts/github_device_flow.py --expected-login cid0980 -- gh api user --jq .login
```

`repo` can grant broad repository access for the authorizing account. Only approve it when that scope is intended. `gh auth login --with-token` has additional scope requirements; this example uses the documented `GH_TOKEN` environment-variable path instead of saving credentials in the CLI config.

## Safety rules for agents

- Never request a password, recovery code, browser cookie, private key, or pasted personal access token.
- Do not ask users to paste OAuth authorization codes into chat; use the provider CLI prompt or a secure, non-logging handoff and keep codes in memory only.
- Let the user sign in and approve the one-time code in their own browser.
- Verify `/user` before any write; stop if the account is not the expected one.
- Keep a user-approved login active in the current workspace across turns until the user explicitly says the task is done. Do not trigger a new login between turns unless the token expires, is revoked, or the process loses state.
- Use tokens only in memory or a child-process environment. Never log, commit, or persist them.
- At task completion, stop the auth process and clear temporary credentials; tell the user how to revoke provider-side access if applicable.
- Limit operations to the explicitly named owner/repository and branch; never force-push or bypass branch protection.
- Read repository instructions and run tests before proposing a push.
- Treat public repositories and commits as visible to everyone.

## RAM-only session broker (`scripts/gh_session.py`)

To avoid re-running GitHub's device login on every push in a headless agent session, start the RAM-only session broker **once**:

```bash
python3 scripts/gh_session.py <github-username> /tmp/gh_session.sock
```

The OAuth token is held **strictly in process RAM** (never written to disk, logs, or URLs) and listens on a `0600` Unix socket until stopped:

```bash
# Push a repo through the active session
echo '{"op":"push","dir":"/path/to/repo","branch":"main"}' | python3 -c "import socket,sys; s=socket.socket(socket.AF_UNIX); s.connect('/tmp/gh_session.sock'); s.sendall(sys.stdin.buffer.read()); print(s.recv(4096).decode())"

# Stop the broker (explicit logout)
echo '{"op":"stop"}' | python3 -c "import socket,sys; s=socket.socket(socket.AF_UNIX); s.connect('/tmp/gh_session.sock'); s.sendall(sys.stdin.buffer.read()); print(s.recv(4096).decode())"
```
