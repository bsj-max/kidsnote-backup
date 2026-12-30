"""Tests for pages with more than Notion's 100 blocks per request (e.g. a 100-photo album)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

try:
    import requests

    import notion_mirror as nm
except ImportError:  # pragma: no cover - requests not installed
    nm = None


class FakeNotion:
    """Stands in for the requests session; refuses more than 100 blocks like the real API."""

    def __init__(self, fail_append=False):
        self.fail_append = fail_append
        self.calls, self.blocks, self.archived = [], [], False

    def _response(self, status, body=None):
        r = requests.Response()
        r.status_code = status
        r.json = lambda: body or {}
        return r

    def _add(self, blocks):
        if len(blocks) > 100:
            return self._response(400)
        self.blocks += blocks
        return self._response(200, {"id": "page-1", "url": "u"})

    def post(self, url, json, **_):
        self.calls.append(("POST", len(json["children"])))
        return self._add(json["children"])

    def patch(self, url, json, **_):
        if json.get("archived"):
            self.archived = True
            return self._response(200)
        self.calls.append(("PATCH", len(json["children"])))
        return self._response(400) if self.fail_append else self._add(json["children"])


@unittest.skipIf(nm is None, "requests not installed")
class PageChunkTest(unittest.TestCase):
    def publish(self, photos, **kw):
        fake = FakeNotion(**kw)
        mirror = nm.NotionMirror("t", "0" * 32, session=fake)
        mirror._prop_title, mirror._prop_report_id, mirror._prop_date = "이름", "Report ID", None
        ids = iter(range(photos))
        kid = mock.Mock()
        kid.get.return_value.content = b"jpg"
        album = {"id": 7, "title": "앨범", "created": "2025-01-08T14:01:02+09:00", "author_name": "교사",
                 "attached_images": [{"id": i, "original": f"https://x/{i}.jpg"} for i in range(photos)]}
        with mock.patch.object(mirror, "_resolve_schema"), \
                mock.patch.object(mirror, "_upload_one_image", side_effect=lambda *a, **k: f"f{next(ids)}"):
            try:
                return fake, mirror.publish_album(album, kid)
            except requests.HTTPError as e:
                return fake, e

    def test_100_photos_are_split_in_order(self):
        fake, res = self.publish(100)
        self.assertEqual(fake.calls, [("POST", 100), ("PATCH", 2)])   # meta + heading + 100 photos
        self.assertEqual([b["image"]["file_upload"]["id"] for b in fake.blocks if b["type"] == "image"],
                         [f"f{i}" for i in range(100)])
        self.assertEqual(res["images_uploaded"], 100)
        self.assertFalse(fake.archived)

    def test_small_album_is_one_request(self):
        fake, _ = self.publish(98)
        self.assertEqual(fake.calls, [("POST", 100)])

    def test_many_chunks(self):
        fake, _ = self.publish(250)
        self.assertEqual(fake.calls, [("POST", 100), ("PATCH", 100), ("PATCH", 52)])

    def test_failed_append_removes_half_page(self):
        fake, res = self.publish(100, fail_append=True)
        self.assertIsInstance(res, requests.HTTPError)
        self.assertTrue(fake.archived)


if __name__ == "__main__":
    unittest.main()
