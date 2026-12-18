import hashlib
from pathlib import Path
import tempfile
import unittest
from pixel_test import PixelLab, TestError

class HarnessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.adb = root / "adb.exe"
        self.adb.touch()
        aapt = root / "aapt.exe"
        aapt.touch()
        apk, test = root / "app.apk", root / "test.apk"
        apk.write_bytes(b"app")
        test.write_bytes(b"test")
        self.cfg = dict(adb_path=str(self.adb), device_serial="USB1234",
                        expected_model="Pixel Test", aapt_path=str(aapt),
                        apk_path=str(apk), apk_sha256=hashlib.sha256(b"app").hexdigest(),
                        test_apk_path=str(test), test_apk_sha256=hashlib.sha256(b"test").hexdigest(),
                        app_package="com.localai.video", test_package="com.localai.video.test")
        self.responses = {
            ("devices", "-l"): "List of devices attached\nUSB1234 device product:pixel\n",
            ("-d", "get-serialno"): "USB1234\n",
            ("get-state",): "device\n",
            ("shell", "getprop", "ro.product.manufacturer"): "Google",
            ("shell", "getprop", "ro.product.model"): "Pixel Test",
            ("shell", "getprop", "ro.build.version.sdk"): "36",
            ("shell", "dumpsys", "battery"): " level: 73\n temperature: 285\n",
        }
        self.calls = []
        self.instrument = "OK (1 test)\nINSTRUMENTATION_CODE: -1\n"

    def fake(self, argv, timeout):
        self.calls.append(argv)
        if argv[0] == self.cfg["aapt_path"]:
            pkg = self.cfg["app_package"] if argv[-1] == self.cfg["apk_path"] else self.cfg["test_package"]
            return "package: name='" + pkg + "' versionCode='1'"
        args = tuple(argv[1:])
        if args[:2] == ("-s", "USB1234"):
            args = args[2:]
        if args[:2] == ("install", "-r"):
            return "Success\n"
        if args[:3] == ("shell", "am", "instrument"):
            return self.instrument
        return self.responses[args]

    def lab(self):
        return PixelLab(self.cfg, self.fake)

    def test_preflight(self):
        r = self.lab().preflight()
        self.assertEqual(r["battery_celsius"], 28.5)
        self.assertNotIn("USB1234", str(r))
        self.assertTrue(r["usb"])

    def test_unauthorized(self):
        self.responses[("devices", "-l")] = "USB1234 unauthorized\n"
        with self.assertRaises(TestError):
            self.lab().preflight()

    def test_wrong_usb(self):
        self.responses[("-d", "get-serialno")] = "OTHER"
        with self.assertRaises(TestError):
            self.lab().preflight()

    def test_wrong_model(self):
        self.responses[("shell", "getprop", "ro.product.model")] = "Pixel Other"
        with self.assertRaises(TestError):
            self.lab().preflight()

    def test_reject_network(self):
        self.cfg["device_serial"] = "192.168.1.2:5555"
        with self.assertRaises(TestError):
            self.lab()

    def test_hash_fail_before_install(self):
        self.cfg["apk_sha256"] = "0" * 64
        with self.assertRaises(TestError):
            self.lab().app_smoke()
        self.assertEqual(self.calls, [])

    def test_smoke(self):
        r = self.lab().app_smoke()
        self.assertEqual(r["tests"], 1)
        self.assertFalse(r["generation_verified"])

    def test_instrument_failure(self):
        self.instrument = "FAILURES!!!\nINSTRUMENTATION_CODE: -1"
        with self.assertRaises(TestError):
            self.lab().app_smoke()

    def test_zero_tests(self):
        self.instrument = "OK (0 tests)\nINSTRUMENTATION_CODE: -1"
        with self.assertRaises(TestError):
            self.lab().app_smoke()

    def test_failed_status_with_ok(self):
        self.instrument = "INSTRUMENTATION_STATUS_CODE: -2\nOK (1 test)\nINSTRUMENTATION_CODE: -1"
        with self.assertRaises(TestError):
            self.lab().app_smoke()

if __name__ == "__main__":
    unittest.main()
