"""Offline tests. Never start capture or send input."""

import sys, time, json, tempfile, unittest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cv2
from scroll_market import Market, compare, resolve
from scroll_reader import read


class Stub:
    def __init__(self):
        self.running = True
        self.state = "READ_SHOP"
        self.deadline = 0
        self.captured_frames = []
        self.index = 0
        self.queue = [{}]

    def stop(self, state):
        self.running = False
        self.state = state

    def next_shop(self):
        self.index += 1
        self.state = "SETTLE"

    def update(self, *args):
        self.state = "WAIT_CLOSE"


with patch.dict(sys.modules, {"automation": SimpleNamespace(ShopScanner=Stub)}):
    from scroll_cycle import ScrollCycle


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame = cv2.imread(str(Path(__file__).with_name("sample.png")))
        cls.rows = read(cls.frame)
        cls.now = time.time()
        cls.name = "Earring LUK Scroll: Greater"
        cls.settings = {
            "world": "Zenith",
            "minimum_discount_percent": 25,
            "refresh_minutes": 60,
            "max_cache_minutes": 120,
        }
        cls.items = {"a": {"name": cls.name, "prices": [80000] * 10, "at": cls.now}}

    def test_reader(self):
        self.assertEqual(
            [r[2] for r in self.rows],
            [(1, n) for n in (59999, 139999, 95000, 39999, 17000)],
        )
        self.assertEqual(self.rows[0][1], self.name)

    def test_compare(self):
        for prices, ok in [
            ([80000] * 10, True),
            ([70000] * 9 + [500000], False),
            ([100000] * 6 + [1000] * 4, False),
            ([99999] * 9, False),
        ]:
            items = {"a": dict(self.items["a"], prices=prices)}
            self.assertEqual(
                bool(compare(self.rows[0], items, self.settings, self.now)[0]), ok
            )
        self.assertIsNone(
            compare(self.rows[0], self.items, self.settings, self.now + 7201)[0]
        )
        self.assertIsNone(resolve("Earring LUK Scroll:...", self.items))
        self.assertIsNone(
            resolve(
                "Earring LUK Scroll: G...",
                dict(self.items, b={"name": "Earring LUK Scroll: Good"}),
            )
        )

    def test_import_and_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "scroll_settings.json").write_text(json.dumps(self.settings))
            k = "basil:0000001"
            data = {
                "sales": [
                    {"time": self.now - 100 + i, "price": 1000 + i} for i in range(12)
                ]
            }
            export = {
                "observed": [
                    [
                        "k",
                        {
                            "world": "Zenith",
                            "row": {"item": self.name, "id": k, "category": "Scrolls"},
                        },
                    ]
                ],
                "cache": [
                    [json.dumps(["Zenith", k]), {"at": self.now * 1000, "data": data}]
                ],
            }
            (path / "meso-market-cache.json").write_text(json.dumps(export))
            m = Market(path)
            self.assertEqual(m.items[k]["prices"], list(range(1011, 1001, -1)))
            import io

            with patch(
                "urllib.request.urlopen",
                return_value=io.BytesIO(json.dumps(data).encode()),
            ) as get:
                m.stop.set()
                m.refresh(True)
                get.assert_not_called()
                m.stop.clear()
                m.refresh(False)
                get.assert_not_called()
                m.refresh(True)
                self.assertEqual(
                    get.call_args.args[0],
                    "https://meso.watch/data/markets/Zenith/item/basil_0000001.json",
                )

    def test_pause(self):
        market = SimpleNamespace(
            items=self.items, settings=self.settings, available=lambda: 1
        )
        with ThreadPoolExecutor(1) as pool:
            s = ScrollCycle(market, pool, lambda: None)
            s.until = time.monotonic() + 14
            win = {"center": (299, 0)}
            s.tick(self.frame, [], win)
            s.job.result()
            s.tick(self.frame, [], win)
            self.assertEqual(s.state, "DEAL")
            self.assertFalse(s.running)
            s.control(win)
            self.assertFalse(s.running)
            s.control(None)
            self.assertTrue(s.running)
            self.assertEqual(s.index, 1)


if __name__ == "__main__":
    unittest.main()
