# Firebase CLI

Firebase authentication is provider-specific; it is not the same OAuth device flow as GitHub.

- For an interactive session, use the official Firebase CLI: `firebase login`.
- On a remote host that cannot receive the browser redirect on localhost, use `firebase login --no-localhost` and complete the browser step yourself.
- For CI/headless automation, Firebase recommends Google Application Default Credentials (ADC).
- `firebase login:ci` / `FIREBASE_TOKEN` is a legacy, less-secure option and is not recommended for new automation.

Never place Firebase credentials or refresh tokens in this public repository. Use the provider's secure credential mechanism for the specific runtime, with only the permissions required.

Reference: [Firebase CLI authentication and CI guidance](https://firebase.google.com/docs/cli).
