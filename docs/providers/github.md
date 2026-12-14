# GitHub CLI

## Official interactive flow

Prefer the GitHub CLI's own login flow when its requested scopes are appropriate:

```sh
gh auth login --hostname github.com --web --git-protocol https --skip-ssh-key
```

The user completes the one-time device authorization in their own browser. Verify the identity before any write:

```sh
gh api user --jq .login
```

## Narrower/headless flow

For a custom OAuth device-flow client, request only the scopes needed by the task and verify `/user` before using the token. If using a token only for one process, pass it as `GH_TOKEN` in that child process's environment; do not print it or store it in the repository.

Note: `gh auth login --with-token` expects a classic personal access token and documents minimum `repo`, `read:org`, and `gist` scopes. Do not add those scopes just to make a narrower OAuth token fit; use the documented `GH_TOKEN` environment path where suitable.

References: [GitHub CLI auth login](https://cli.github.com/manual/gh_auth_login), [GitHub App user access tokens](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app).
