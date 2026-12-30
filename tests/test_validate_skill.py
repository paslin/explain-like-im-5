import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_skill import validate_skill


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_skill(base: Path, name: str = "explain-like-im-5", description: str | None = None, body: str = "Explain clearly.") -> Path:
    desc = description or "Explain technical terms in plain English."
    root = base / name
    write(root / "SKILL.md", f"---\nname: {name}\ndescription: {desc}\nlicense: MIT\n---\n\n{body}\n")
    return root


class ValidateSkillTests(unittest.TestCase):
    def test_accepts_valid_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(root / "references" / "word-swaps.md", "# Words\n")
            body = "See `references/word-swaps.md` and [the guide](references/word-swaps.md)."
            make_skill(Path(tmp), body=body)
            self.assertEqual(validate_skill(root), [])

    def test_frontmatter_keys(self):
        for field, expected in [
            ("name: second", ["SKILL.md: duplicate frontmatter key: name"]),
            ("author: Ada", ["SKILL.md: unexpected frontmatter key: author"]),
            ("compatibility: Python 3", []),
        ]:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                root = make_skill(Path(tmp))
                path = root / "SKILL.md"
                text = path.read_text(encoding="utf-8")
                write(path, text.replace("license: MIT", f"license: MIT\n{field}"))
                self.assertEqual(validate_skill(root), expected)

    def test_missing_skill_md(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("SKILL.md not found", validate_skill(tmp)[0])

    def test_malformed_eval_files(self):
        grader = "graders/01-check.md"
        for file, replacement, error in [
            ("prompt.md", None, "missing prompt.md"),
            ("case.yaml", None, "missing case.yaml"),
            ("case.yaml", "name: example\n", "case.yaml: missing schema_version"),
            (grader, "Check.", f"{grader}: missing grader frontmatter"),
            (grader, "---\nname: check\n---\nCheck.", f"{grader}: missing grader frontmatter"),
        ]:
            with self.subTest(file=file, replacement=replacement), tempfile.TemporaryDirectory() as tmp:
                root = make_skill(Path(tmp))
                case = root / "evals" / "example"
                write(case / "prompt.md", "---\ntags: [x]\n---\n\nHello\n")
                write(case / "case.yaml", 'schema_version: "1.1"\nname: example\n')
                write(case / grader, "---\ntype: llm\n---\n\nCheck.\n")
                self.assertEqual(validate_skill(root), [])
                if replacement is None:
                    (case / file).unlink()
                else:
                    write(case / file, replacement)
                self.assertEqual(validate_skill(root), [f"evals/example: {error}" if replacement is None
                                                        else f"evals/example/{error}"])

    def test_missing_frontmatter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(root / "SKILL.md", "# No frontmatter\n")
            self.assertTrue(any("frontmatter" in e for e in validate_skill(root)))

    def test_unclosed_frontmatter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(root / "SKILL.md", "---\nname: explain-like-im-5\ndescription: x\n")
            self.assertTrue(any("not closed" in e for e in validate_skill(root)))

    def test_name_must_be_kebab_and_match_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp), name="ExplainLikeIm5")
            errors = validate_skill(root)
            self.assertTrue(any("kebab-case" in e for e in errors))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "wrong-folder"
            write(root / "SKILL.md", "---\nname: explain-like-im-5\ndescription: Plain English.\n---\n\nBody.\n")
            self.assertTrue(any("must match the folder" in e for e in validate_skill(root)))

    def test_description_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp), description="x" * 1025)
            self.assertTrue(any("max is 1024" in e for e in validate_skill(root)))
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp), description="Use <angle> brackets")
            self.assertTrue(any("angle brackets" in e for e in validate_skill(root)))

    def test_empty_body_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp), body="")
            self.assertTrue(any("body is empty" in e for e in validate_skill(root)))

    def test_body_line_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp), body="\n".join(["line"] * 501))
            self.assertTrue(any("max is 500" in e for e in validate_skill(root)))

    def test_missing_backtick_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp), body="Read `references/missing.md` first.")
            self.assertTrue(any("referenced file does not exist" in e for e in validate_skill(root)))

    def test_missing_markdown_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(root / "README.md", "[Guide](docs/missing.md)\n")
            self.assertTrue(any("link target does not exist" in e for e in validate_skill(root)))

    def test_links_inside_fenced_examples_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp), body="Example:\n~~~markdown\n![](missing.png)\n~~~")
            write(
                root / "README.md",
                "Examples:\n  ````markdown\n[example](not-a-file.md)\n"
                "```\n[still in the fence](another-example.md)\n"
                "~~~~\n[wrong closing marker](example.md)\n"
                "````  \n",
            )
            self.assertEqual(validate_skill(root), [])

    def test_links_outside_fenced_examples_still_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(
                root / "README.md",
                "[before](before.md)\n~~~\n[example](ignored.md)\n~~~\n"
                "[after](after.md)\n[Site](https://example.com) [Top](#top)\n",
            )
            self.assertEqual(
                validate_skill(root),
                [
                    "README.md: link target does not exist: before.md",
                    "README.md: link target does not exist: after.md",
                ],
            )

    def test_unclosed_fenced_example_extends_to_end_of_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(root / "README.md", "Example:\n```\n[example](ignored.md)\n")
            self.assertEqual(validate_skill(root), [])

    def test_external_links_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(root / "README.md", "[Site](https://example.com) [Top](#top)\n")
            self.assertEqual(validate_skill(root), [])

    def test_image_without_alt_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(root / "assets" / "icon.svg", "<svg/>")
            write(root / "README.md", '<img src="assets/icon.svg">\n')
            errors = validate_skill(root)
            self.assertTrue(any("missing an alt attribute" in e for e in errors), errors)

    def test_image_with_empty_alt_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(root / "assets" / "icon.svg", "<svg/>")
            write(root / "README.md", '<img src="assets/icon.svg" alt="">\n')
            self.assertEqual(validate_skill(root), [])

    def test_image_with_descriptive_alt_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(root / "assets" / "icon.svg", "<svg/>")
            write(root / "README.md", '<img src="assets/icon.svg" alt="ELI5 icon">\n')
            self.assertEqual(validate_skill(root), [])

    def test_nested_skill_md_rejected_outside_evals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            write(root / "references" / "SKILL.md", "---\nname: nested\ndescription: x\n---\n")
            self.assertTrue(any("only one SKILL.md" in e for e in validate_skill(root)))

    def test_evals_require_prompt_case_and_grader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            case = root / "evals" / "bad-case"
            write(case / "prompt.md", "---\ntags: [x]\n---\n\nHello\n")
            write(case / "case.yaml", 'schema_version: "1.1"\nname: bad-case\n')
            errors = validate_skill(root)
            self.assertTrue(any("missing graders" in e for e in errors))
            self.assertFalse(any("prompt.md" in e for e in errors))
            self.assertFalse(any("case.yaml" in e for e in errors))

    def test_eval_case_name_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill(Path(tmp))
            case = root / "evals" / "one-case"
            write(case / "prompt.md", "---\ntags: [x]\n---\n\nHello\n")
            write(case / "case.yaml", 'schema_version: "1.1"\nname: other-case\n')
            write(case / "graders" / "01-check.md", "---\ntype: llm\n---\n\nCheck.\n")
            self.assertTrue(any("must match the folder" in e for e in validate_skill(root)))


class RepoSkillTests(unittest.TestCase):
    def test_repo_skill_is_valid(self):
        self.assertEqual(validate_skill(ROOT), [])

    def test_repo_has_eval_cases(self):
        cases = [p for p in (ROOT / "evals").iterdir() if p.is_dir()]
        self.assertGreaterEqual(len(cases), 3)


if __name__ == "__main__":
    unittest.main()
