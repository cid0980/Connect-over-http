# Firebase CLI

Firebase authentication is provider-specific; it is not the same OAuth device flow as GitHub.

- For an interactive session, use the official Firebase CLI: `firebase login`.
- On a remote host that cannot receive the browser redirect on localhost, use `firebase login --no-localhost` and complete the browser step yourself.
- For CI/headless automation, Firebase recommends Google Application Default Credentials (ADC).
- `firebase login:ci` / `FIREBASE_TOKEN` is a legacy, less-secure option and is not recommended for new automation.

Never place Firebase credentials or refresh tokens in this public repository. Use the provider's secure credential mechanism for the specific runtime, with only the permissions required.

Reference: [Firebase CLI authentication and CI guidance](https://firebase.google.com/docs/cli).

## Sign in on a remote or agent machine with the script

`scripts/firebase_remote_login.py` wraps `firebase login --no-localhost` the way the GitHub example wraps the device
flow: you sign in in your own browser, one command runs with that sign-in, and nothing stays behind.

```sh
npm install -g firebase-tools
python3 scripts/firebase_remote_login.py --expected-email you@example.com -- firebase projects:list
```

1. The script prints Google's sign-in link and a session ID.
2. Open the link, check that the session ID matches and sign in. Google shows an authorization code.
3. Give the code back to the waiting CLI: type it (hidden) in the terminal, or paste it into the one-time page whose
   address the script prints.
4. The command runs. When it ends, the script signs out and deletes the temporary credentials.

Unlike GitHub's device flow, the code has to travel back to the machine that asked for it.

- The code page listens on 127.0.0.1. From another device, use port forwarding or a tunnel, for example
  `ssh -L 8799:127.0.0.1:8799 host`. The page has no TLS, so use `--host` only on a network you trust.
- If your browser cannot reach that page (some sandboxes keep their ports private), do not send the code through chat.
  Use a private tunnel or port forwarding, or run `firebase login` on your own computer instead.
- To keep a sign-in across several tasks, give the script a long-running command and stop it when you are done.

The wrapper has an offline test: `python3 -m unittest discover tests`.
