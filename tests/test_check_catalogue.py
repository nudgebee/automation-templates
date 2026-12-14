"""The catalogue check catches a pack change whose catalogue entry was not updated."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import check_catalogue  # noqa: E402

CATALOGUE = """# Task agents this source offers.
name: test
bees:
  - name: demo
    source: ./bees/demo
    version: {version}
    checksum: {checksum}
    tags: [demo]
"""


class CheckCatalogueTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "bees", "demo", ".bee"))
        os.makedirs(os.path.join(self.root, "bees", "demo", "agents"))
        os.makedirs(os.path.join(self.root, ".bee-catalogue"))
        self.write("bees/demo/.bee/bee.yaml", "name: demo\nversion: 1.0.0\n")
        self.write("bees/demo/agents/demo.md", "Do the thing.\n")

    def write(self, rel, text):
        with open(os.path.join(self.root, rel), "w") as f:
            f.write(text)

    def pin(self, version, checksum):
        self.write(".bee-catalogue/catalogue.yaml", CATALOGUE.format(version=version, checksum=checksum))

    def test_the_checksum_is_the_servers(self):
        # sha256 over "<sha256 of the file>  <path>\\n" per file, in path order.
        import hashlib

        lines = sorted(
            (rel, hashlib.sha256(text.encode()).hexdigest())
            for rel, text in ((".bee/bee.yaml", "name: demo\nversion: 1.0.0\n"), ("agents/demo.md", "Do the thing.\n"))
        )
        want = hashlib.sha256("".join(f"{d}  {r}\n" for r, d in lines).encode()).hexdigest()
        self.assertEqual(want, check_catalogue.folder_checksum(os.path.join(self.root, "bees", "demo")))

    def test_a_matching_entry_passes(self):
        self.pin("1.0.0", check_catalogue.folder_checksum(os.path.join(self.root, "bees", "demo")))
        errs, _ = check_catalogue.check(self.root)
        self.assertEqual([], errs)

    def test_a_changed_pack_with_the_old_pin_fails_and_fix_repairs_it(self):
        self.pin("1.0.0", check_catalogue.folder_checksum(os.path.join(self.root, "bees", "demo")))
        self.write("bees/demo/.bee/bee.yaml", "name: demo\nversion: 1.0.1\n")
        errs, want = check_catalogue.check(self.root)
        self.assertEqual(2, len(errs))
        self.assertIn("catalogue pins version 1.0.0, its manifest is 1.0.1", errs[0])
        self.assertIn("does not match the folder", errs[1])

        check_catalogue.fix(want, os.path.join(self.root, ".bee-catalogue", "catalogue.yaml"))
        errs, _ = check_catalogue.check(self.root)
        self.assertEqual([], errs)
        with open(os.path.join(self.root, ".bee-catalogue", "catalogue.yaml")) as f:
            text = f.read()
        self.assertIn("# Task agents this source offers.", text, "the rest of the file is kept")
        self.assertIn("tags: [demo]", text)


if __name__ == "__main__":
    unittest.main()
