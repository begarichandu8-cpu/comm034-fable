from io import BytesIO
from unittest import TestCase
import hashlib
from app import create_app
from profiles import Memory, FIELDS


class HttpTests(TestCase):
    def setUp(self):
        self.store = Memory()
        self.http = create_app(self.store).test_client()

    def send(self, raw=b"Blue bird.", show=FIELDS):
        return self.http.post("/inspect", data={"show": list(show),
                          "story": (BytesIO(raw), "small.txt")})

    def test_sample_set(self):
        res = self.http.get("/samples")
        self.assertEqual(len(res.json), 3)
        self.assertEqual([self.send(r["text"].encode()).json["words"]
                          for r in res.json], [37, 38, 27])

    def test_partial(self):
        self.assertEqual(list(self.send(show=["terms"]).json["measures"]), ["terms"])
        self.assertEqual(list(self.send(show=["openings"]).json["measures"]), ["openings"])
        self.assertEqual(self.send(show=[]).status_code, 400)

    def test_wait(self):
        self.store.claim(hashlib.sha256(b"Blue bird.").hexdigest(),None,{"until": 9999999999})
        response = self.send()
        self.assertEqual(response.status_code,202)
        self.assertEqual(response.headers["Retry-After"], "1")

    def test_request_errors(self):
        self.assertEqual(self.http.post("/inspect").status_code, 400)
        self.assertEqual(self.send(b"x"*206000).status_code, 413)
        self.assertEqual(self.send(b"\xff").status_code, 400)
        self.assertEqual(self.http.post("/publish").status_code, 400)
        self.assertEqual(self.http.get("/inspect").status_code, 405)

    def test_publication(self):
        self.send()
        self.assertEqual(self.http.get("/library.json").json["totals"]["stories"],0)
        r = self.http.post("/publish",headers={"X-Fable":"publish"})
        self.assertEqual(r.json["added"],1)
        self.assertEqual(self.http.get("/library.json").json["totals"]["stories"],1)
        self.assertEqual(self.http.post("/publish",headers={"X-Fable":"publish"}).status_code,429)
