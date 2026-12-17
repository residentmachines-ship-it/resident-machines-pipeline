"""ensure_columns must widen the calendar tab before writing new headers past its last column."""
import os
import unittest

os.environ.setdefault("CALENDAR_SHEET_ID", "sheet")

from pipeline.common import Calendar, _google_reason


class _Call:
    def __init__(self, fn):
        self.fn = fn

    def execute(self):
        return self.fn()


class FakeSheets:
    def __init__(self, head, cols):
        self.head, self.cols, self.writes = list(head), cols, []

    def spreadsheets(self):
        return self

    def values(self):
        return self

    def get(self, spreadsheetId, range=None, fields=None):
        if range is not None:
            return _Call(lambda: {"values": [self.head]})
        return _Call(lambda: {"sheets": [{"properties": {"sheetId": 7, "title": "calendar",
                                                          "gridProperties": {"columnCount": self.cols}}}]})

    def batchUpdate(self, spreadsheetId, body):
        def run():
            req = body["requests"][0]["appendDimension"]
            assert req["dimension"] == "COLUMNS" and req["sheetId"] == 7
            self.cols += req["length"]
            return {}
        return _Call(run)

    def update(self, spreadsheetId, range, valueInputOption, body):
        def run():
            last = range.split(":")[1].rstrip("1")
            n = 0
            for ch in last:
                n = n * 26 + (ord(ch) - 64)
            if n > self.cols:
                raise AssertionError("write past the grid")
            self.head += body["values"][0]
            self.writes.append(range)
            return {}
        return _Call(run)


def make(head, cols):
    cal = Calendar.__new__(Calendar)
    cal.svc, cal.sid = FakeSheets(head, cols), "sheet"
    cal.reload()
    return cal


class GridTest(unittest.TestCase):
    def test_widens_narrow_tab(self):
        head = [f"c{i}" for i in range(30)]
        cal = make(head, 30)
        added = cal.ensure_columns(head + ["batch_id", "render_attempts", "cleaned_at"])
        self.assertEqual(added, ["batch_id", "render_attempts", "cleaned_at"])
        self.assertEqual(cal.svc.cols, 33)
        self.assertEqual(cal.svc.writes, ["calendar!AE1:AG1"])

    def test_leaves_wide_tab(self):
        head = [f"c{i}" for i in range(30)]
        cal = make(head, 40)
        cal.ensure_columns(head + ["x"])
        self.assertEqual(cal.svc.cols, 40)

    def test_reason_text(self):
        class E:
            content = b'{"error": {"code": 400, "message": "Range (calendar!AE1:AG1) exceeds grid limits."}}'
        self.assertIn("exceeds grid limits", _google_reason(E()))
        class Bad:
            content = b"not json"
        self.assertEqual(_google_reason(Bad()), "no reason given")


if __name__ == "__main__":
    unittest.main()
