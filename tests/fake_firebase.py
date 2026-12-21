#!/usr/bin/env python3
"""Acts enough like `firebase login --no-localhost` and `firebase logout` to test the wrapper offline."""
import os
import sys

config = os.path.join(os.environ["XDG_CONFIG_HOME"], "configstore")
credentials = os.path.join(config, "firebase-tools.json")

if sys.argv[1] == "logout":
    open(os.environ["FAKE_LOGOUT_MARK"], "w").write("logged out")
    os.remove(credentials)
    sys.exit(0)

open("firebase-debug.log", "w").write("may hold secrets")
print("? Enable Gemini in Firebase features? (Y/n) ", end="", flush=True)
if input().strip() != "n":
    sys.exit("expected the wrapper to answer no")
print("\nTo sign in to the Firebase CLI:\n\n1. Take note of your session ID:\n\n   AB12C\n")
print("2. Visit the URL below and follow the instructions:\n\n   https://auth.firebase.tools/login?code_challenge=x&session=y\n")
if input("? Enter authorization code: ").strip() != "4/0-good_code.123":
    sys.exit("Error: Unable to authenticate with that code")
os.makedirs(config, exist_ok=True)
open(credentials, "w").write("{}")
print("\n+  Success! Logged in as owner@example.com")
