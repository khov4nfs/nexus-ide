import importlib.util
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("review", Path(__file__).with_name("collect-native-source-review.py"))
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class SourceReviewTests(unittest.TestCase):
    def test_tracked_modified_bytes_and_no_git_or_untracked_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "source.c").write_text("original\n")
            subprocess.run(["git", "-C", str(root), "add", "source.c"], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=CI", "-c", "user.email=ci@example.invalid",
                            "commit", "-qm", "fixture"], check=True)
            (root / "source.c").write_text("patched\n")
            (root / "private-cache").write_text("not tracked")
            path = Path(tmp) / "bundle.tar.gz"
            revisions = {}
            with tarfile.open(path, "x:gz") as archive:
                review.tracked_tree(archive, root, "nexus", revisions)
            with tarfile.open(path) as archive:
                self.assertEqual(archive.getnames(), ["nexus/source.c"])
                self.assertEqual(archive.extractfile("nexus/source.c").read(), b"patched\n")
            self.assertEqual(revisions["nexus"], review.git(root, "rev-parse", "HEAD").decode().strip())

    def test_unsafe_path(self):
        for value in ("../secret", "/absolute", "foo/.git/config", ""):
            with self.assertRaises(ValueError):
                review.safe_relative(value)


if __name__ == "__main__":
    unittest.main()
