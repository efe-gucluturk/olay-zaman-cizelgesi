import sys
import unittest
from datetime import timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import zaman as z  # noqa: E402

S = Path(__file__).resolve().parent.parent / "samples"
UTC = timezone.utc


class Tests(unittest.TestCase):
    def test_formats(self):
        for line in ("2026-12-18T03:10:00Z x", "2026-12-18 03:10:00 x", "Dec 18 03:10:00 h x",
                     '1.1.1.1 - - [18/Dec/2026:06:10:00 +0300] "GET /"', "1797563400 olay"):
            self.assertIsNotNone(z.parse_time(line, 2026, UTC), line)

    def test_clf_timezone_converted(self):
        t = z.parse_time('[18/Dec/2026:06:10:55 +0300]', 2026, UTC).astimezone(UTC)
        self.assertEqual((t.hour, t.minute), (3, 10))

    def test_merge_order(self):
        parts, skipped = [], 0
        for n in ("auth.log", "access.log", "app.log"):
            ev, sk = z.load(S / n, n, 2026, UTC)
            parts.append(ev)
            skipped += sk
        merged = z.merge(parts)
        self.assertEqual([e[1] for e in merged], ["auth.log", "auth.log", "access.log", "app.log", "access.log"])
        self.assertEqual(skipped, 1)
        self.assertEqual(merged, sorted(merged, key=lambda e: (e[0], e[1])))

    def test_html_escapes(self):
        ev = [(z.parse_time("2026-12-18 03:00:00 x", 2026, UTC), "a", "<script>alert(1)</script>")]
        out = z.render(ev, "html")
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)

    def test_csv_injection_guard(self):
        ev = [(z.parse_time("2026-12-18 03:00:00 x", 2026, UTC), "a", "=cmd|' /C calc'!A0")]
        self.assertIn("'=cmd", z.render(ev, "csv"))

    def test_invalid_date(self):
        self.assertIsNone(z.parse_time("2026-13-45 99:99:99 x", 2026, UTC))

    def test_cli(self):
        self.assertEqual(z.main([str(S / "auth.log"), str(S / "access.log"), "--format", "csv", "--year", "2026"]), 0)
        self.assertEqual(z.main([str(S / "yok.log")]), 2)


if __name__ == "__main__":
    unittest.main()
