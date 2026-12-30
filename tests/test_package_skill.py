import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from package_skill import build_package
from validate_skill import validate_skill


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_skill(base: Path) -> Path:
    root = base / "explain-like-im-5"
    write(root / "SKILL.md", "---\nname: explain-like-im-5\ndescription: Plain English.\nlicense: MIT\n---\n\nBody.\n")
    write(root / "LICENSE", "MIT\n")
    write(root / "README.md", "# Readme\n")
    write(root / "references" / "words.md", "# Words\n")
    write(root / "assets" / "icon.svg", "<svg/>\n")
    write(root / "evals" / "case" / "prompt.md", "---\ntags: [x]\n---\n\nHello\n")
    write(root / "evals" / "case" / "case.yaml", 'schema_version: "1.1"\nname: case\n')
    write(root / "evals" / "case" / "graders" / "01-check.md", "---\ntype: llm\n---\n\nCheck.\n")
    write(root / "tests" / "test_x.py", "pass\n")
    write(root / "scripts" / "tool.py", "pass\n")
    write(root / ".github" / "workflows" / "ci.yml", "name: CI\n")
    return root


class PackageSkillTests(unittest.TestCase):
    def test_extracted_package_passes_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp) / "src")
            write(root / "SKILL.md", (root / "SKILL.md").read_text(encoding="utf-8")
                  + "\nSee [words](references/words.md).\n")
            archive = build_package(root, Path(tmp) / "dist")
            destination = Path(tmp) / "unpacked"
            with zipfile.ZipFile(archive) as package:
                package.extractall(destination)
            self.assertEqual(validate_skill(destination / root.name), [])

    def test_package_contains_only_runtime_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp) / "src")
            archive = build_package(root, Path(tmp) / "dist")
            self.assertEqual(archive.name, "explain-like-im-5.skill")
            names = set(zipfile.ZipFile(archive).namelist())
            self.assertEqual(
                names,
                {
                    "explain-like-im-5/SKILL.md",
                    "explain-like-im-5/LICENSE",
                    "explain-like-im-5/references/words.md",
                    "explain-like-im-5/assets/icon.svg",
                },
            )

    def test_package_bytes_are_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp) / "src")
            first = build_package(root, Path(tmp) / "a").read_bytes()
            second = build_package(root, Path(tmp) / "b").read_bytes()
            self.assertEqual(first, second)

    def test_invalid_skill_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bad-skill"
            write(root / "SKILL.md", "no frontmatter\n")
            with self.assertRaises(ValueError):
                build_package(root, Path(tmp) / "dist")

    def test_skill_content_matches_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp) / "src")
            archive = build_package(root, Path(tmp) / "dist")
            with zipfile.ZipFile(archive) as zf:
                self.assertEqual(
                    zf.read("explain-like-im-5/SKILL.md"),
                    (root / "SKILL.md").read_bytes(),
                )

    def test_repo_skill_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = build_package(ROOT, Path(tmp))
            names = set(zipfile.ZipFile(archive).namelist())
            self.assertIn("explain-like-im-5/SKILL.md", names)
            self.assertIn("explain-like-im-5/references/word-swaps.md", names)
            self.assertFalse(any(name.startswith("explain-like-im-5/evals/") for name in names))


if __name__ == "__main__":
    unittest.main()
