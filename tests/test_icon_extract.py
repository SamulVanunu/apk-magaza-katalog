#!/usr/bin/env python3
"""process_inbox.py ikon cikarim testleri.

Calistirma (repo kokunden): python3 tests/test_icon_extract.py -v
"""

import importlib.util
import io
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("process_inbox", ROOT / "tools" / "process_inbox.py")
process_inbox = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(process_inbox)

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def png_bytes(size=(64, 64), color=(10, 20, 30, 255)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGBA", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def webp_bytes(size=(48, 48), color=(200, 30, 30, 255)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGBA", size, color).save(buffer, format="WEBP")
    return buffer.getvalue()


class StubApk:
    """pyaxmlparser.APK'nin ikon saglayan kucuk alternatifi."""

    def __init__(self, icon_value):
        self._icon_value = icon_value

    def get_app_icon(self):
        return self._icon_value


def fake_apk(directory: Path, entry_name: str, payload: bytes) -> Path:
    apk_path = directory / "sahte.apk"
    with zipfile.ZipFile(apk_path, "w") as archive:
        archive.writestr(entry_name, payload)
    return apk_path


class ExtractIconTest(unittest.TestCase):
    def setUp(self):
        self.workdir = Path(tempfile.mkdtemp(prefix="icon-test-"))
        self.output = self.workdir / "ikon.png"

    def tearDown(self):
        shutil.rmtree(self.workdir, ignore_errors=True)

    def extract(self, apk, apk_path):
        return process_inbox.Processor().extract_icon(apk, apk_path, self.output)

    def test_apk_ici_yol_dizgisi_webp_ise_png_yazilir(self):
        """ByeByeDPI hatasi: get_app_icon() 'res/x.webp' donduruyordu."""
        apk_path = fake_apk(self.workdir, "res/x.webp", webp_bytes())
        self.addCleanup(apk_path.unlink, missing_ok=True)

        self.assertTrue(self.extract(StubApk("res/x.webp"), apk_path))
        written = self.output.read_bytes()
        self.assertTrue(written.startswith(PNG_MAGIC), "PNG sihirli numarasi bekleniyor")
        with Image.open(io.BytesIO(written)) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, (48, 48))

    def test_bayt_donusu_png_oldugu_gibi_korunur(self):
        payload = png_bytes()
        apk_path = fake_apk(self.workdir, "res/x.png", payload)
        self.addCleanup(apk_path.unlink, missing_ok=True)

        self.assertTrue(self.extract(StubApk(payload), apk_path))
        self.assertEqual(self.output.read_bytes(), payload)

    def test_bayt_donusu_webp_png_cevrilir(self):
        payload = webp_bytes(size=(32, 32))
        apk_path = fake_apk(self.workdir, "res/x.webp", payload)
        self.addCleanup(apk_path.unlink, missing_ok=True)

        self.assertTrue(self.extract(StubApk(payload), apk_path))
        self.assertTrue(self.output.read_bytes().startswith(PNG_MAGIC))

    def test_ikon_yoksa_dosya_olusturulmaz(self):
        apk_path = fake_apk(self.workdir, "AndroidManifest.xml", b"<manifest/>")
        self.addCleanup(apk_path.unlink, missing_ok=True)

        self.assertFalse(self.extract(StubApk(None), apk_path))
        self.assertFalse(self.output.exists())

    def test_arsivde_olmayan_yol_rededilir(self):
        apk_path = fake_apk(self.workdir, "AndroidManifest.xml", b"<manifest/>")
        self.addCleanup(apk_path.unlink, missing_ok=True)

        self.assertFalse(self.extract(StubApk("res/olmayan.webp"), apk_path))
        self.assertFalse(self.output.exists())

    def test_to_png_bytes_png_girdisini_degistirmez(self):
        payload = png_bytes()
        self.assertEqual(process_inbox.to_png_bytes(payload), payload)


class GercekApkTest(unittest.TestCase):
    """Repo'daki ByeByeDPI APK'si ile regresyon (dosya varsa)."""

    APK_PATH = ROOT / "apk" / "byedpi-1.7.8.apk"

    @unittest.skipUnless(APK_PATH.exists(), "apk/byedpi-1.7.8.apk repo'da yok")
    def test_byedpi_ikonu_png_olarak_cikar(self):
        from pyaxmlparser import APK

        workdir = Path(tempfile.mkdtemp(prefix="icon-real-"))
        self.addCleanup(shutil.rmtree, workdir, True)
        output = workdir / "byedpi.png"

        ok = process_inbox.Processor().extract_icon(APK(str(self.APK_PATH)), self.APK_PATH, output)
        self.assertTrue(ok)
        self.assertTrue(output.read_bytes().startswith(PNG_MAGIC))


if __name__ == "__main__":
    unittest.main(verbosity=2)
