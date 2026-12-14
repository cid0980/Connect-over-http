# Agent instructions

- Treat this repository as a guide, not as a credential store.
- Use only official provider authentication flows and official CLI tools.
- Never request or print passwords, recovery codes, cookies, private keys, client secrets, or access tokens.
- Do not ask users to paste OAuth authorization codes into chat; use the provider CLI prompt or a secure, non-logging handoff and keep the code in memory only.
- Let the account owner approve login in their own browser.
- Verify the account and the exact resource before making changes.
- Keep an approved login active in the current workspace across turns until the user explicitly says the work is done. Do not ask for reauthentication between turns unless the token expires, is revoked, or the process loses its state.
- Pass tokens only in memory or to a child process through its environment. Never persist them in files, command-line arguments, logs, or commits.
- At completion, stop the auth process and clear temporary credentials; tell the user how to revoke provider-side access if applicable.
- Follow the provider's least-privilege permissions. Do not add scopes just to satisfy a tool if a narrower supported method is available.
- Stop if a provider does not offer a safe documented headless flow; do not scrape browser sessions or bypass MFA.
- For repository changes, read local instructions, protect the requested branch, never force-push, and run relevant tests before pushing.
