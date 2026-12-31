"""Tests for the phone page in docs/ (index.html, app.js, booking.js, data.js).

Run them from the project folder, together with the other tests:
    python -m unittest discover -s tests -v

The page works out the ride day and the cheat sheet in JavaScript. WebAnswersTest runs
docs/booking.js with Node (https://nodejs.org) and compares its answers with
train_ticket.py. Without Node on the computer those tests are skipped; on GitHub
Actions they must run.
"""
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import unittest
from datetime import date, datetime
from html.parser import HTMLParser
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build_web
import settings_window
import stations
import train_ticket

DOCS = os.path.join(ROOT, "docs")
NODE = shutil.which("node")
ON_GITHUB = os.environ.get("GITHUB_ACTIONS") == "true"

# A Thursday afternoon, the last half minute of that Thursday, a Friday (two more days on sale),
# the three seconds around a full minute, a leap day and a Sunday.
MOMENTS = ["2026-12-31T14:00:00", "2026-12-31T23:59:30", "2027-01-01T00:00:10", "2027-01-01T09:30:00",
           "2027-01-02T06:29:59", "2027-01-02T06:30:59", "2027-01-02T06:31:00",
           "2028-02-29T12:00:00", "2027-03-07T23:30:30"]
OPEN_ATS = ["", "00:00", "06:30", "23:30"]
SECONDS = [2 * 3600 + 5 * 60 + 9, 5 * 60 + 9, 9, 0.2, 0, -5, 3600, 59.01, 60]
TYPED = ["台北", "臺中", " 中壢 ", "中", "", "xx", "台"]
CHOICES = [
    {"startStation": "1000-臺北", "endStation": "1100-中壢", "rideWeekday": 5, "openAt": "",
     "windowStart": "09:00", "windowEnd": "11:00", "trainType": "自強(3000)", "tickets": 1},
    {"startStation": "7000-花蓮", "endStation": "4400-高雄", "rideWeekday": 0, "openAt": "00:00",
     "windowStart": "00:00", "windowEnd": "23:59", "trainType": "", "tickets": 6},
    {"startStation": "1000-臺北", "endStation": "1000-臺北", "rideWeekday": 5, "openAt": "",
     "windowStart": "09:00", "windowEnd": "11:00", "trainType": "莒光", "tickets": 2},
    {"startStation": "1000-臺北", "endStation": "1100-中壢", "rideWeekday": 6, "openAt": "",
     "windowStart": "11:00", "windowEnd": "11:00", "trainType": "普悠瑪", "tickets": 3},
    {"startStation": "3300-臺中", "endStation": "1000-臺北", "rideWeekday": 4, "openAt": "23:30",
     "windowStart": "18:30", "windowEnd": "09:00", "trainType": "自強", "tickets": 4},
]
RIDE_DAY = "2027-01-30"


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as file:
        return file.read()


class Page(HTMLParser):
    """Collects the tags of an HTML file as (name, {attribute: value}) pairs."""

    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def all(self, name):
        return [attributes for tag, attributes in self.tags if tag == name]


def the_page():
    page = Page()
    page.feed(read("docs", "index.html"))
    return page


def as_settings(choice):
    """A choice of the phone page, written the way train_ticket.py keeps its settings."""
    return {"start_station": choice["startStation"], "end_station": choice["endStation"],
            "window_start": choice["windowStart"], "window_end": choice["windowEnd"],
            "train_type": choice["trainType"], "tickets": choice["tickets"],
            "ride_weekday": choice["rideWeekday"], "mode": "own_browser", "open_at": choice["openAt"]}


class WebDataTest(unittest.TestCase):
    def test_the_data_the_page_reads_is_up_to_date(self):
        # Fails after the stations or the choices changed and nobody ran: python tools/build_web.py
        self.assertEqual(read("docs", "data.js"), build_web.page_text(),
                         "docs/data.js is out of date. Run: python tools/build_web.py")

    def test_the_data_holds_what_the_exe_offers(self):
        data = build_web.page_data()
        self.assertEqual(data["stations"], stations.STATIONS)
        self.assertEqual(data["weekdays"], settings_window.WEEKDAYS)
        self.assertEqual(data["times"], settings_window.TIMES)
        self.assertEqual([data["openNow"]] + data["openTimes"], settings_window.OPEN_TIMES)
        self.assertEqual({each["text"]: each["value"] for each in data["trainTypes"]}, settings_window.TRAIN_TYPES)
        self.assertEqual({each["value"] for each in data["trainTypes"]}, set(train_ticket.TRAIN_TYPES) | {""})
        self.assertEqual(data["maxTickets"], train_ticket.MAX_TICKETS)
        self.assertEqual((data["daysAhead"], data["friday"], data["fridayExtraDays"]),
                         (train_ticket.BOOKING_DAYS_AHEAD, train_ticket.FRIDAY, train_ticket.FRIDAY_EXTRA_DAYS))

    def test_the_button_opens_the_page_the_exe_opens(self):
        data = build_web.page_data()
        self.assertEqual(data["bookingUrl"], train_ticket.BOOKING_URL)
        self.assertTrue(data["bookingUrl"].startswith("https://www.railway.gov.tw/"))

    def test_the_first_choice_shown_can_be_used(self):
        defaults = build_web.page_data()["defaults"]
        train_ticket.check_settings(as_settings(defaults))   # raises when it cannot
        self.assertEqual(defaults["openAt"], "")              # nobody is made to wait by default


class WebPageFilesTest(unittest.TestCase):
    def test_the_page_loads_only_its_own_files(self):
        page = the_page()
        loaded = ([each["src"] for each in page.all("script")] + [each["href"] for each in page.all("link")]
                  + [each["src"] for each in page.all("img")])
        for name in ("data.js", "booking.js", "app.js"):
            self.assertIn(name, loaded)
        for name in loaded:
            with self.subTest(file=name):
                self.assertNotRegex(name, r"^(\w+:|//|/)")   # no other site, no other folder
                self.assertTrue(os.path.isfile(os.path.join(DOCS, name)))
        # No script written into the page itself: the rule below would refuse to run it.
        self.assertTrue(all("src" in each for each in page.all("script")))

    def test_the_page_cannot_send_anything(self):
        rules = [each["content"] for each in the_page().all("meta")
                 if each.get("http-equiv") == "Content-Security-Policy"]
        self.assertEqual(len(rules), 1)
        self.assertIn("default-src 'none'", rules[0])
        self.assertNotIn("connect-src", rules[0])      # with the line above: no requests at all
        self.assertIn("form-action 'none'", rules[0])
        self.assertNotIn("unsafe", rules[0])
        for name in ("app.js", "booking.js"):
            with self.subTest(file=name):
                self.assertNotRegex(read("docs", name),
                                    r"fetch\(|XMLHttpRequest|sendBeacon|WebSocket|EventSource|geolocation|cookie")

    def test_the_page_has_no_box_for_an_id_number(self):
        # The only boxes to type in are the two that find a station by name.
        page = the_page()
        boxes = page.all("input") + page.all("textarea")
        self.assertEqual([(each.get("type"), each.get("id")) for each in boxes],
                         [("search", "from-find"), ("search", "to-find")])
        self.assertEqual(page.all("form"), [])
        # The phone keeps the route and the times, and the moment "next" was pressed. Nothing else.
        kept = re.findall(r'\bstore\("(\w+)", (\w+),', read("docs", "app.js"))
        self.assertEqual(kept, [("localStorage", "CHOICE_KEY"), ("sessionStorage", "PRESSED_KEY")])

    def test_the_page_is_laid_out_for_a_phone(self):
        page = the_page()
        self.assertEqual(page.all("html")[0]["lang"], "zh-Hant")
        viewports = [each["content"] for each in page.all("meta") if each.get("name") == "viewport"]
        self.assertEqual(len(viewports), 1)
        self.assertIn("width=device-width", viewports[0])
        self.assertNotIn("user-scalable=no", viewports[0])   # people may still zoom in
        # iPhones zoom the whole page in when a box with text smaller than 16px is tapped.
        styles = read("docs", "app.css")
        for box in ("select", 'input[type="search"]'):
            with self.subTest(box=box):
                size = re.search(r"\n%s \{[^}]*font-size: (\d+)px" % re.escape(box), styles)
                self.assertGreaterEqual(int(size.group(1)), 16)

    def test_links_to_other_sites_open_in_a_new_tab_without_passing_anything_on(self):
        page = the_page()
        new_tab = [link for link in page.all("a") if link.get("target") == "_blank"]
        self.assertIn("action", [link.get("id") for link in new_tab])
        for link in new_tab:
            with self.subTest(link=link.get("id") or link.get("href")):
                self.assertIn("noopener", link["rel"])
                self.assertIn("noreferrer", link["rel"])
        self.assertIn('rel = "noopener noreferrer"', read("docs", "app.js"))

    def test_every_part_of_the_page_the_script_asks_for_is_there(self):
        ids = {each["id"] for tag, each in the_page().tags if "id" in each}
        asked = set(re.findall(r'byId\("([\w-]+)"\)', read("docs", "app.js")))
        self.assertTrue(asked)
        self.assertEqual(asked - ids, set())

    def test_the_home_screen_icons_are_the_sizes_they_say(self):
        page = the_page()
        manifests = [each["href"] for each in page.all("link") if each.get("rel") == "manifest"]
        self.assertEqual(manifests, ["app.webmanifest"])
        manifest = json.loads(read("docs", "app.webmanifest"))
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(manifest["start_url"], "./")        # works under /get_train_ticket/ on GitHub Pages
        icons = [(each["src"], each["sizes"]) for each in manifest["icons"]]
        icons += [(each["href"], "180x180") for each in page.all("link") if each.get("rel") == "apple-touch-icon"]
        self.assertGreaterEqual(len(icons), 3)
        for name, sizes in icons:
            with self.subTest(icon=name):
                with open(os.path.join(DOCS, name), "rb") as file:
                    header = file.read(24)
                self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual("%sx%s" % struct.unpack(">II", header[16:24]), sizes)

    def test_github_pages_serves_the_folder_as_it_is(self):
        # Without this empty file GitHub Pages runs the folder through Jekyll first.
        # One in docs/ and one in the top folder: Pages can be set to publish either of them.
        self.assertTrue(os.path.isfile(os.path.join(DOCS, ".nojekyll")))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, ".nojekyll")))

    def test_the_short_address_leads_to_the_page(self):
        # When Pages publishes the top folder, the phone page sits at .../get_train_ticket/docs/.
        # index.html in the top folder sends .../get_train_ticket/ there, so one address works either way.
        door = Page()
        door.feed(read("index.html"))
        forwards = [each["content"] for each in door.all("meta") if each.get("http-equiv") == "refresh"]
        self.assertEqual(forwards, ["0; url=docs/"])
        self.assertEqual([each["href"] for each in door.all("a")], ["docs/"])   # for a browser that does not forward
        self.assertEqual(door.all("script"), [])
        self.assertEqual([each["href"] for each in door.all("link")], ["docs/"])
        self.assertEqual(door.all("img"), [])


class WebAnswersTest(unittest.TestCase):
    """docs/booking.js, run with Node, against train_ticket.py."""

    @classmethod
    def setUpClass(cls):
        if NODE is None:
            if ON_GITHUB:
                raise AssertionError("Node is missing on GitHub Actions, so the phone page went unchecked.")
            raise unittest.SkipTest("Node is not installed, so docs/booking.js cannot be run here.")
        asked = {"moments": MOMENTS, "openAts": OPEN_ATS, "seconds": SECONDS, "typed": TYPED,
                 "choices": [{"choice": choice, "rideDay": RIDE_DAY} for choice in CHOICES]}
        done = subprocess.run([NODE, os.path.join(ROOT, "tests", "web_values.js")], input=json.dumps(asked),
                              capture_output=True, encoding="utf-8", timeout=60)
        if done.returncode != 0:
            raise AssertionError("tests/web_values.js failed:\n%s" % done.stderr)
        cls.printed = json.loads(done.stdout)

    def each_moment(self):
        self.assertEqual([answer["moment"] for answer in self.printed["moments"]], MOMENTS)
        for answer in self.printed["moments"]:
            yield datetime.fromisoformat(answer["moment"]), answer

    def test_node_read_the_same_data(self):
        self.assertEqual(self.printed["data"], json.loads(json.dumps(build_web.page_data())))

    def test_a_day_is_written_the_way_the_railway_writes_it(self):
        for now, answer in self.each_moment():
            with self.subTest(moment=answer["moment"]):
                self.assertEqual(answer["today"], now.date().isoformat())
                self.assertEqual(answer["weekday"], now.weekday())
                self.assertEqual(answer["slashDate"], now.strftime("%Y/%m/%d"))
                self.assertEqual(answer["dayText"], "%s（%s）" % (now.strftime("%Y/%m/%d"),
                                                               settings_window.WEEKDAYS[now.weekday()]))

    def test_the_latest_day_on_sale_is_the_same(self):
        fridays = 0
        for now, answer in self.each_moment():
            fridays += now.weekday() == train_ticket.FRIDAY
            with self.subTest(moment=answer["moment"]):
                self.assertEqual(answer["latest"], [train_ticket.latest_bookable_ride_day(now.date(), weekday).isoformat()
                                                    for weekday in range(7)])
        self.assertGreaterEqual(fridays, 2)   # the Friday rule was really tried

    def test_waiting_for_a_time_books_the_same_day(self):
        for now, answer in self.each_moment():
            for open_at in OPEN_ATS:
                with self.subTest(moment=answer["moment"], open_at=open_at):
                    web = answer["openAts"][open_at]
                    opening = train_ticket.next_time(now, open_at) if open_at else now
                    self.assertEqual(web["opening"], opening.strftime("%Y-%m-%dT%H:%M:%S"))
                    self.assertEqual(web["rideDays"],
                                     [train_ticket.ride_day_at_opening(now, weekday, open_at).isoformat()
                                      for weekday in range(7)])

    def test_the_countdown_reads_the_same(self):
        self.assertEqual(self.printed["countdown"], [settings_window.countdown_text(each) for each in SECONDS])

    def test_typing_part_of_a_name_finds_the_station(self):
        found = dict(zip(TYPED, self.printed["typed"]))
        for typed, answer in found.items():
            self.assertEqual(answer["sameName"], settings_window.same_name(typed))
        self.assertEqual(found["台北"]["found"], ["1000-臺北"])              # 台 finds 臺
        self.assertEqual(found["臺中"]["found"][0], "3300-臺中")             # the exact name comes first
        self.assertIn("2210-臺中港", found["臺中"]["found"])
        self.assertEqual(found[" 中壢 "]["found"], ["1100-中壢"])
        self.assertEqual(found[""]["found"], stations.STATIONS)             # nothing typed: every station
        self.assertEqual(found["xx"]["found"], [])
        self.assertEqual(set(found["中"]["found"]), {each for each in stations.STATIONS if "中" in each})
        # Every station is the first answer when its own name is typed.
        self.assertEqual(self.printed["names"], settings_window.NAMES)
        self.assertEqual(self.printed["ownName"], stations.STATIONS)

    def test_a_choice_is_refused_when_the_exe_refuses_it(self):
        refused = 0
        for choice, web in zip(CHOICES, self.printed["choices"]):
            with self.subTest(choice=choice):
                try:
                    train_ticket.check_settings(as_settings(choice))
                    self.assertEqual(web["problem"], "")
                except ValueError:
                    refused += 1
                    self.assertTrue(web["problem"])
        self.assertGreaterEqual(refused, 3)

    def test_what_to_fill_in_is_what_the_exe_lists(self):
        ride_day = date.fromisoformat(RIDE_DAY)
        for choice, web in zip(CHOICES, self.printed["choices"]):
            with self.subTest(choice=choice):
                with mock.patch.multiple(train_ticket, START_STATION=choice["startStation"],
                                         END_STATION=choice["endStation"], WINDOW_START=choice["windowStart"],
                                         WINDOW_END=choice["windowEnd"], TRAIN_TYPE=choice["trainType"],
                                         TICKETS=choice["tickets"]):
                    rows = train_ticket.what_to_fill_in(ride_day)
                self.assertEqual(web["rows"], [{"name": name, "value": value, "copy": copy or ""}
                                               for name, value, copy in rows])

    def test_the_cheat_sheet_can_be_drawn(self):
        for choice, web in zip(CHOICES, self.printed["choices"]):
            with self.subTest(choice=choice):
                sheet = web["sheet"]
                self.assertEqual(sheet["action"], {"label": "打開台鐵訂票頁", "href": train_ticket.BOOKING_URL})
                self.assertIn(choice["startStation"].split("-", 1)[1], sheet["route"])
                self.assertIn(choice["endStation"].split("-", 1)[1], sheet["route"])
                self.assertIn("2027/01/30（週六）", sheet["when"])
                self.assertTrue(1 <= len(sheet["steps"]) <= 6)      # the page has six circled numbers
                filled = [step for step in sheet["steps"] if step["lines"]]
                self.assertEqual(len(filled), 1)
                # The ID number comes first, as on the railway's page, and the page has none to copy.
                self.assertEqual(filled[0]["lines"][0], {"name": "身分證字號", "value": "自己輸入", "copy": ""})
                self.assertEqual(filled[0]["lines"][1:], web["rows"])
                for step in sheet["steps"]:
                    self.assertTrue(step["title"])


class NothingPersonalInThePageTest(unittest.TestCase):
    """The page holds no ID number, phone or e-mail: the person types the ID on the railway's page."""

    def test_the_page_has_no_id_number_phone_or_email(self):
        files = [("docs", name) for name in sorted(os.listdir(DOCS))
                 if name.endswith((".html", ".js", ".css", ".webmanifest"))]
        files += [("index.html",), ("tools", "build_web.py"), ("tests", "web_values.js")]
        self.assertGreaterEqual(len(files), 8)
        for parts in files:
            text = read(*parts)
            with self.subTest(file="/".join(parts)):
                self.assertEqual(re.findall(r"(?<![0-9A-Za-z])[A-Z][0-9A-Z]\d{8}(?!\d)", text), [])
                self.assertEqual(re.findall(r"(?<!\d)09\d{2}-?\d{3}-?\d{3}(?!\d)", text), [])
                self.assertEqual(re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", text), [])


if __name__ == "__main__":
    unittest.main()
