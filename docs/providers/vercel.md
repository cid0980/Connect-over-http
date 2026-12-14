# Vercel CLI

Vercel has its own authentication flow; it is not the GitHub or Firebase flow.

## Interactive login

```sh
vercel login
vercel whoami
```

`vercel login` creates a CLI session. Use `vercel whoami` to verify the signed-in account before acting on a project.

## CI and remote automation

Use a Vercel access token in the `VERCEL_TOKEN` environment variable for the child process that needs it. Avoid `--token` in automation because command arguments can appear in process lists and logs. Scope the token to one project or team when possible, and revoke it when the task is complete.

```sh
VERCEL_TOKEN="$TOKEN_FROM_SECRET_STORE" vercel whoami
```

Do not commit `.vercel` credentials or tokens. A public guide can describe the flow, but it cannot grant an agent access; each runtime needs its own user-approved session or secret.

References: [Vercel CLI login](https://vercel.com/docs/cli/login), [Vercel CLI token options](https://vercel.com/docs/cli/global-options), [Vercel access tokens](https://vercel.com/docs/accounts/access-tokens).
