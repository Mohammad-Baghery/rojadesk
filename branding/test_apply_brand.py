import base64
import shutil
import tempfile
import unittest
from pathlib import Path

import apply_brand
from apply_brand import BrandError

KEY = base64.b64encode(bytes(range(32))).decode()
BRAND = {
    "app_name": "Acme-Desk",
    "company": "Acme Co., Ltd.",
    "website_url": "https://acme.example/app?a=1",
    "privacy_url": "",
    "source_url": "https://github.com/acme/desk",
    "server": "rd.acme.example",
    "server_public_key": KEY,
    "hide_account": False,
}


class ValidateTest(unittest.TestCase):
    def test_accepts_valid_brands(self):
        apply_brand.validate(BRAND)
        apply_brand.validate({**BRAND, "server": "203.0.113.7:21116"})
        apply_brand.validate({**BRAND, "server": "", "server_public_key": ""})

    def test_shipped_brand_file_is_valid(self):
        apply_brand.load_brand()

    def test_rejects_invalid_values(self):
        for change in (
            {"app_name": "My Desk"},
            {"app_name": "دسک"},
            {"app_name": "RustDesk2"},
            {"company": 'A" B'},
            {"company": "A & B"},
            {"website_url": "acme.example"},
            {"source_url": "https://x/'$a"},
            {"server": "https://rd.acme.example"},
            {"server": ""},
            {"server_public_key": ""},
            {"server_public_key": "abc"},
            {"server_public_key": base64.b64encode(bytes(64)).decode()},
            {"hide_account": "yes"},
            {"typo": "x"},
        ):
            with self.subTest(change), self.assertRaises(BrandError):
                apply_brand.validate({**BRAND, **change})


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        for relative in apply_brand.replacements(BRAND):
            (self.root / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(apply_brand.ROOT / relative, self.root / relative)

    def read(self, relative):
        return (self.root / relative).read_bytes().decode("utf-8")

    def test_applies_and_can_be_repeated_with_another_brand(self):
        self.assertTrue(apply_brand.apply(BRAND, self.root))
        self.assertEqual(apply_brand.apply(BRAND, self.root), [])

        rust = self.read("src/brand.rs")
        self.assertIn('const APP_NAME: &str = "Acme-Desk";', rust)
        self.assertIn('const SERVER: &str = "rd.acme.example";', rust)
        self.assertIn(f'const SERVER_PUBLIC_KEY: &str = "{KEY}";', rust)
        self.assertIn("const HIDE_ACCOUNT: bool = false;", rust)
        self.assertIn(
            'VALUE "OriginalFilename", "acme-desk.exe" "\\0"',
            self.read("flutter/windows/runner/Runner.rc"),
        )

        other = {**BRAND, "app_name": "Other", "server": "", "server_public_key": ""}
        self.assertTrue(apply_brand.apply(other, self.root))
        for relative in apply_brand.replacements(other):
            self.assertNotIn("Acme-Desk", self.read(relative))

    def test_check_does_not_write(self):
        before = self.read("src/brand.rs")
        self.assertIn("src/brand.rs", apply_brand.apply(BRAND, self.root, write=False))
        self.assertEqual(self.read("src/brand.rs"), before)

    def test_keeps_line_endings(self):
        path = self.root / "Cargo.toml"
        for newline in (b"\n", b"\r\n"):
            text = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", newline)
            path.write_bytes(text)
            apply_brand.apply({**BRAND, "app_name": f"N{len(newline)}"}, self.root)
            self.assertEqual(path.read_bytes().count(b"\r\n") > 0, newline == b"\r\n")


if __name__ == "__main__":
    unittest.main()
