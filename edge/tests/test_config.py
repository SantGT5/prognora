import os
import subprocess
import sys
import tempfile
import unittest

from cryptography.fernet import Fernet

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")
REQUIRED = {"MODEL_KEY": "test-key", "DB_PASSWORD": "test-password", "STRUCTURE_ID": "s-1"}


def run_python(*args, env):
    """Run Python in edge/app with only these environment variables."""
    return subprocess.run([sys.executable, *args], cwd=APP, env=env, capture_output=True, text=True, timeout=30)


class RequiredSettingsTest(unittest.TestCase):
    def test_service_stops_with_a_clear_message(self):
        for name in REQUIRED:
            others = {k: v for k, v in REQUIRED.items() if k != name}
            for case, env in (("missing", others), ("empty", {**others, name: ""})):
                with self.subTest(name=name, case=case):
                    result = run_python("main.py", env=env)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stderr, f"{name} is missing: set it in .env\n")  # one line, no traceback


class SettingValuesTest(unittest.TestCase):
    def read(self, name, **env):
        result = run_python("-c", f"import config; print(repr(config.{name}))", env={**REQUIRED, **env})
        self.assertEqual(result.stderr, "")
        return result.stdout.strip()

    def test_given_value_is_used(self):
        self.assertEqual(self.read("MODEL_KEY"), "'test-key'")
        self.assertEqual(self.read("WINDOW", WINDOW_SIZE="7"), "7")

    def test_default_is_used_when_optional_setting_is_absent(self):
        self.assertEqual(self.read("DB_HOST"), "'db'")
        self.assertEqual(self.read("WINDOW"), "100")


class ModelKeyTest(unittest.TestCase):
    def start(self, key, model_file):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "model.enc")
            with open(path, "wb") as f:
                f.write(model_file)
            return run_python("main.py", env={**REQUIRED, "MODEL_KEY": key, "MODEL_PATH": path})

    def test_unusable_key_or_damaged_model_stops_with_a_clear_message(self):
        key = Fernet.generate_key().decode()
        model_file = Fernet(key.encode()).encrypt(b"{}")
        cases = {
            "wrong key": (Fernet.generate_key().decode(), model_file),
            "malformed key": ("not a key", model_file),
            "cut-off key": (key[:-5], model_file),
            "damaged model": (key, model_file[:-5]),
        }
        for case, (used_key, used_file) in cases.items():
            with self.subTest(case):
                result = self.start(used_key, used_file)
                self.assertNotEqual(result.returncode, 0)
                # the whole output: one line, no traceback, no key
                self.assertEqual(
                    result.stderr,
                    "can't unlock the model: MODEL_KEY in .env is wrong or incomplete, or the model file is damaged\n",
                )

    def test_missing_model_file_is_not_reported_as_a_bad_key(self):
        result = run_python("main.py", env={**REQUIRED, "MODEL_PATH": "/no/such/file"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("FileNotFoundError", result.stderr)
        self.assertNotIn("can't unlock the model", result.stderr)


if __name__ == "__main__":
    unittest.main()
