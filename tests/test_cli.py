import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import package_skill
import validate_skill


class CliTests(unittest.TestCase):
    def assert_command(self, module, args, status, message):
        output = io.StringIO()
        with redirect_stdout(output):
            result = module.main([module.__name__ + ".py", *args])
        self.assertEqual(result, status)
        self.assertIn(message, output.getvalue())

    def test_wrong_argument_count(self):
        self.assert_command(validate_skill, [], 1, "Usage: python scripts/validate_skill.py")
        self.assert_command(package_skill, ["src", "out", "extra"], 1, "Usage: python scripts/package_skill.py")

    def test_validate_valid_skill(self):
        self.assert_command(validate_skill, [str(ROOT)], 0, "Skill is valid:")

    def test_invalid_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            for module in (validate_skill, package_skill):
                with self.subTest(command=module.__name__):
                    self.assert_command(module, [tmp], 1, "error: SKILL.md not found")
