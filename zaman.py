#!/usr/bin/env python3
"""zaman - farklı log dosyalarını tek bir zaman çizelgesinde birleştirir (olay müdahalesi için).

Desteklenen zaman biçimleri: ISO-8601 (2026-12-18T03:10:00Z / 2026-12-18 03:10:00), syslog
(Dec 18 03:10:00), Apache/Nginx CLF ([18/Dec/2026:03:10:00 +0300]), epoch saniye.
Çıktı: metin, CSV veya HTML (tüm değerler HTML-escape edilir). Sadece okur, ağ yok.
Saat dilimi belirtilmemiş kayıtlar UTC kabul edilir (--tz-saat ile kaydırılabilir).
"""
from __future__ import annotations

import argparse
import csv
import html
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

MAX_BYTES = 100 * 1024 * 1024
CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
ISO = re.compile(r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(?:\.\d+)?\s*(Z|[+-]\d{2}:?\d{2})?")
CLF = re.compile(r"\[(\d{2}/[A-Za-z]{3}/\d{4}):(\d{2}:\d{2}:\d{2})\s*([+-]\d{4})?\]")
SYSLOG = re.compile(r"^([A-Z][a-z]{2})\s+(\d{1,2})\s(\d{2}:\d{2}:\d{2})\b")
EPOCH = re.compile(r"^\s*(\d{10})(?:\.\d+)?\s")


def _tz(s: str | None, default: timezone) -> timezone:
    if not s or s == "Z":
        return timezone.utc if s == "Z" else default
    s = s.replace(":", "")
    sign = 1 if s[0] == "+" else -1
    return timezone(sign * timedelta(hours=int(s[1:3]), minutes=int(s[3:5])))


def parse_time(line: str, year: int, default_tz: timezone) -> datetime | None:
    try:
        if m := ISO.search(line):
            d = datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M:%S")
            return d.replace(tzinfo=_tz(m.group(3), default_tz))
        if m := CLF.search(line):
            d = datetime.strptime(f"{m.group(1)} {m.group(2)}", "%d/%b/%Y %H:%M:%S")
            return d.replace(tzinfo=_tz(m.group(3), default_tz))
        if m := SYSLOG.match(line):
            d = datetime.strptime(f"{year} {m.group(1)} {m.group(2)} {m.group(3)}", "%Y %b %d %H:%M:%S")
            return d.replace(tzinfo=default_tz)
        if m := EPOCH.match(line):
            return datetime.fromtimestamp(int(m.group(1)), tz=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None
    return None


def load(path: Path, label: str, year: int, tz: timezone) -> tuple[list[tuple[datetime, str, str]], int]:
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("dosya çok büyük")
    events, skipped = [], 0
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\r\n")
            if not line.strip():
                continue
            t = parse_time(line, year, tz)
            if t is None:
                skipped += 1
            else:
                events.append((t.astimezone(timezone.utc), label, CTRL.sub("?", line)[:500]))
    return events, skipped


def merge(parts: list[list[tuple[datetime, str, str]]]) -> list[tuple[datetime, str, str]]:
    return sorted((e for p in parts for e in p), key=lambda e: (e[0], e[1]))


def csv_safe(v: str) -> str:
    return "'" + v if v[:1] in "=+-@\t\r" else v


def render(events, fmt: str) -> str:
    if fmt == "csv":
        import io
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["zaman_utc", "kaynak", "olay"])
        for t, src, line in events:
            w.writerow([t.strftime("%Y-%m-%d %H:%M:%S"), csv_safe(src), csv_safe(line)])
        return buf.getvalue()
    if fmt == "html":
        rows = "".join(
            f"<tr><td>{html.escape(t.strftime('%Y-%m-%d %H:%M:%S'))}</td><td>{html.escape(src)}</td>"
            f"<td>{html.escape(line)}</td></tr>" for t, src, line in events)
        return ("<!doctype html><meta charset=utf-8><title>Zaman çizelgesi</title>"
                "<style>body{font:14px sans-serif}td{padding:2px 8px;border-bottom:1px solid #ddd;vertical-align:top}"
                "td:nth-child(3){font-family:monospace}</style>"
                f"<table><tr><th>UTC</th><th>Kaynak</th><th>Olay</th></tr>{rows}</table>")
    return "\n".join(f"{t:%Y-%m-%d %H:%M:%S}  [{src}]  {line}" for t, src, line in events) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Log dosyalarını tek zaman çizelgesinde birleştirir")
    ap.add_argument("dosyalar", nargs="+", type=Path)
    ap.add_argument("--format", choices=["text", "csv", "html"], default="text")
    ap.add_argument("--year", type=int, default=datetime.now().year, help="syslog satırları için yıl")
    ap.add_argument("--tz-saat", type=float, default=0.0, help="saat dilimi belirtilmemiş kayıtlar için UTC farkı (saat)")
    ap.add_argument("--cikti", type=Path, help="çıktıyı bu dosyaya yaz")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    tz = timezone(timedelta(hours=args.tz_saat))
    parts, skipped = [], 0
    for p in args.dosyalar:
        try:
            ev, sk = load(p, p.name, args.year, tz)
        except (OSError, ValueError):
            print(f"Hata: {CTRL.sub('?', p.name)} okunamadı.", file=sys.stderr)
            return 2
        parts.append(ev)
        skipped += sk
    out = render(merge(parts), args.format)
    if args.cikti:
        args.cikti.write_text(out, encoding="utf-8")
    else:
        sys.stdout.write(out)
    print(f"{sum(map(len, parts))} olay birleştirildi, {skipped} satır zamansız olduğu için atlandı.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
