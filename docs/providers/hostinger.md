# Hostinger CLI

Hostinger provides an official CLI with browser sign-in and API-token authentication. These are Hostinger-specific credentials; they cannot be reused for GitHub, Firebase, or Vercel.

## Browser sign-in

```sh
hostinger auth login
hostinger auth status
```

The CLI caches and refreshes browser-login credentials. Keep its configuration in an ephemeral location for a temporary agent session, and run `hostinger auth logout` when finished.

## API-token automation

Generate a token in hPanel → API. For automation, prefer `HOSTINGER_API_TOKEN` in the child process environment rather than writing it to `~/.hostinger.yaml` or the repository:

```sh
HOSTINGER_API_TOKEN="$TOKEN_FROM_SECRET_STORE" hostinger auth status
```

Treat the token as a password. Never echo it, put it in arguments, or commit it. Revoke it in hPanel when no longer needed.

References: [Hostinger CLI](https://docs.hostinger.com/api-reference/cli), [Hostinger security and API-token guidance](https://docs.hostinger.com/account/security).
