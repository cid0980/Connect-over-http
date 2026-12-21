"""Run with: python3 -m unittest discover tests"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "firebase_remote_login.py")
FAKE = os.path.join(HERE, "fake_firebase.py")
SHOW = "import os; print('CONFIG', os.environ['XDG_CONFIG_HOME'], os.listdir(os.environ['XDG_CONFIG_HOME']))"


class RemoteLogin(unittest.TestCase):
    def run_login(self, code, *options):
        work = tempfile.mkdtemp()
        mark = os.path.join(work, "logout")
        env = dict(os.environ, FAKE_LOGOUT_MARK=mark, PYTHONUNBUFFERED="1")
        proc = subprocess.Popen(
            [sys.executable, SCRIPT, "--firebase", FAKE, "--port", "0", "--timeout", "30", *options, "--", sys.executable, "-c", SHOW],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=work, text=True)
        output, page = "", None
        while not page:
            line = proc.stdout.readline()
            self.assertTrue(line, "the script stopped before showing the code page")
            output += line
            found = re.search(r"(http://127\.0\.0\.1:\d+/\S+)", line)
            page = found and found.group(1)
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(page.rsplit("/", 1)[0] + "/", timeout=10)
        form = urllib.request.urlopen(page, timeout=10).read().decode()
        self.assertIn("AB12C", form)
        urllib.request.urlopen(page, urllib.parse.urlencode({"code": code}).encode(), timeout=40).read()
        rest, errors = proc.communicate(timeout=60)
        self.assertFalse(os.path.exists(os.path.join(work, "firebase-debug.log")), "CLI logs stay out of your directory")
        return proc.returncode, output + rest, errors, mark

    def test_runs_the_command_signed_in_then_signs_out(self):
        status, output, errors, mark = self.run_login("4/0-good_code.123", "--expected-email", "Owner@example.com")
        self.assertEqual(status, 0, errors)
        self.assertIn("Signed in as owner@example.com.", output)
        home = re.search(r"CONFIG (\S+) \[.*'configstore'", output).group(1)
        self.assertFalse(os.path.exists(home), "the credentials are deleted afterwards")
        self.assertTrue(os.path.exists(mark), "and the CLI signed out")
        self.assertNotIn("good_code", output + errors)

    def test_stops_when_another_account_signs_in(self):
        status, output, errors, mark = self.run_login("4/0-good_code.123", "--expected-email", "someone@else.com")
        self.assertEqual(status, 1)
        self.assertNotIn("CONFIG", output)
        self.assertTrue(os.path.exists(mark))

    def test_a_wrong_code_runs_nothing(self):
        status, output, errors, mark = self.run_login("4/0-wrong_code.999")
        self.assertEqual(status, 1)
        self.assertNotIn("CONFIG", output)
        self.assertIn("did not complete", errors)


if __name__ == "__main__":
    unittest.main()
