"""Tests for the parts of the script that do not need a browser.

Run them from the project folder:
    python -m unittest discover -s tests -v
"""
import os
import re
import sys
import tempfile
import unittest
from datetime import date, timedelta
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import settings_window
import stations
import train_ticket


class TrainTicketTestCase(unittest.TestCase):
    """Puts the settings and file locations back after each test."""

    def setUp(self):
        self.settings_before = train_ticket.current_settings()
        self.files_before = (train_ticket.SETTINGS_FILE, train_ticket.BOOKED_FILE, train_ticket.ID_FILE)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        train_ticket.SETTINGS_FILE = os.path.join(folder.name, "settings.ini")
        train_ticket.BOOKED_FILE = os.path.join(folder.name, "logs", "booked.txt")
        train_ticket.ID_FILE = os.path.join(folder.name, ".env", "id.txt")

    def tearDown(self):
        train_ticket.apply_settings(self.settings_before)
        train_ticket.SETTINGS_FILE, train_ticket.BOOKED_FILE, train_ticket.ID_FILE = self.files_before


class RideDayTest(TrainTicketTestCase):
    def test_monday_books_the_saturday_26_days_later(self):
        # The example in the README: run on Monday 2026/11/30, ride on 2026/12/26.
        self.assertEqual(train_ticket.latest_bookable_ride_day(date(2026, 11, 30), weekday=5), date(2026, 12, 26))

    def test_thursday_still_books_the_same_saturday(self):
        self.assertEqual(train_ticket.latest_bookable_ride_day(date(2026, 12, 3), weekday=5), date(2026, 12, 26))

    def test_friday_reaches_the_weekend_after(self):
        # On Fridays the following Saturday and Sunday are on sale too.
        self.assertEqual(train_ticket.latest_bookable_ride_day(date(2026, 12, 4), weekday=5), date(2027, 1, 2))
        self.assertEqual(train_ticket.latest_bookable_ride_day(date(2026, 12, 4), weekday=6), date(2027, 1, 3))

    def test_other_weekdays(self):
        self.assertEqual(train_ticket.latest_bookable_ride_day(date(2026, 12, 2), weekday=6), date(2026, 12, 27))

    def test_ride_day_is_the_wanted_weekday_and_already_on_sale(self):
        for offset in range(60):
            today = date(2026, 12, 1) + timedelta(days=offset)
            days_on_sale = 30 if today.weekday() == 4 else 28
            for weekday in range(7):
                ride_day = train_ticket.latest_bookable_ride_day(today, weekday)
                self.assertEqual(ride_day.weekday(), weekday)
                self.assertLessEqual(ride_day, today + timedelta(days=days_on_sale))
                self.assertGreater(ride_day, today + timedelta(days=days_on_sale - 7))

    def test_weekday_defaults_to_the_setting(self):
        train_ticket.apply_settings({**self.settings_before, "ride_weekday": 6})
        self.assertEqual(train_ticket.latest_bookable_ride_day(date(2026, 12, 2)).weekday(), 6)


class SettingsTest(TrainTicketTestCase):
    def test_the_defaults_are_valid(self):
        train_ticket.check_settings(self.settings_before)

    def test_bad_settings_are_refused(self):
        bad_changes = [
            {"tickets": 0},
            {"tickets": 7},
            {"ride_weekday": 7},
            {"window_start": "11:00", "window_end": "09:00"},
            {"window_start": "09:00", "window_end": "09:00"},
            {"window_end": "10:15"},
            {"window_start": "24:00"},
            {"start_station": "臺北"},
            {"end_station": self.settings_before["start_station"]},
        ]
        for change in bad_changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                train_ticket.check_settings({**self.settings_before, **change})

    def test_no_settings_file_means_none(self):
        self.assertIsNone(train_ticket.read_settings_file())

    def test_saved_settings_come_back_the_same(self):
        chosen = {"start_station": "1020-板橋", "end_station": "1210-新竹", "window_start": "18:00",
                  "window_end": "20:00", "train_type": "", "tickets": 2, "ride_weekday": 6}
        train_ticket.write_settings_file(chosen)
        self.assertEqual(train_ticket.read_settings_file(), chosen)

    def test_a_file_with_only_some_values_keeps_the_other_defaults(self):
        with open(train_ticket.SETTINGS_FILE, "w", encoding="utf-8") as file:
            file.write("[route]\ntickets = 3\n")
        self.assertEqual(train_ticket.read_settings_file(), {**self.settings_before, "tickets": 3})

    def test_a_file_saved_by_notepad_with_a_byte_order_mark_is_read(self):
        with open(train_ticket.SETTINGS_FILE, "w", encoding="utf-8-sig") as file:
            file.write("[route]\nend_station = 1210-新竹\n")
        self.assertEqual(train_ticket.read_settings_file()["end_station"], "1210-新竹")

    def test_a_broken_file_is_refused(self):
        for text in ("[route]\ntickets = two\n", "[route]\ntickets = 9\n", "[route]\nwindow_end = 08:00\n"):
            with self.subTest(text=text):
                with open(train_ticket.SETTINGS_FILE, "w", encoding="utf-8") as file:
                    file.write(text)
                with self.assertRaises(ValueError):
                    train_ticket.read_settings_file()

    def test_applying_settings_changes_what_the_script_looks_for(self):
        train_ticket.apply_settings({**self.settings_before, "start_station": "1020-板橋", "train_type": ""})
        self.assertEqual(train_ticket.START_STATION, "1020-板橋")
        self.assertEqual(train_ticket.train_type_name(), "any type")

    def test_bad_settings_are_not_applied(self):
        with self.assertRaises(ValueError):
            train_ticket.apply_settings({**self.settings_before, "tickets": 99})
        self.assertEqual(train_ticket.current_settings(), self.settings_before)


def train(name, departure, business=False, has_seats=True, has_booking_button=True):
    return {"name": name, "departure": departure, "arrival": "12:00", "business": business,
            "has_seats": has_seats, "has_booking_button": has_booking_button}


class PickTrainsTest(TrainTicketTestCase):
    def setUp(self):
        super().setUp()
        train_ticket.apply_settings({**self.settings_before, "window_start": "09:00", "window_end": "11:00",
                                     "train_type": "自強(3000)"})

    def names(self, trains):
        return [each["name"] for each in trains]

    def test_only_the_wanted_type_inside_the_time_window(self):
        regular, business = train_ticket.pick_trains([
            train("自強(3000) 110", "08:59"),
            train("自強(3000) 112", "09:00"),
            train("莒光 511", "09:30"),
            train("自強(3000) 116", "10:59"),
            train("自強(3000) 118", "11:00"),
        ])
        self.assertEqual(self.names(regular), ["自強(3000) 112", "自強(3000) 116"])
        self.assertEqual(business, [])

    def test_full_trains_and_trains_without_a_booking_button_are_left_out(self):
        regular, _ = train_ticket.pick_trains([
            train("自強(3000) 112", "09:00", has_seats=False),
            train("自強(3000) 114", "09:30", has_booking_button=False),
            train("自強(3000) 116", "10:00"),
        ])
        self.assertEqual(self.names(regular), ["自強(3000) 116"])

    def test_business_class_rows_are_kept_apart(self):
        regular, business = train_ticket.pick_trains([
            train("自強(3000) 112", "09:00", business=True),
            train("自強(3000) 112", "09:00", has_seats=False),
        ])
        self.assertEqual(regular, [])
        self.assertEqual(self.names(business), ["自強(3000) 112"])

    def test_any_train_type(self):
        train_ticket.apply_settings({**train_ticket.current_settings(), "train_type": ""})
        regular, _ = train_ticket.pick_trains([train("莒光 511", "09:30"), train("自強(3000) 116", "10:00")])
        self.assertEqual(self.names(regular), ["莒光 511", "自強(3000) 116"])

    def test_train_number(self):
        self.assertEqual(train_ticket.number_of(train("自強(3000) 116", "10:00")), "116")
        # The result page writes the number right after the type, as seen on 2026/12/02.
        self.assertEqual(train_ticket.number_of(train("自強(3000)193", "09:39")), "193")

    def test_names_written_without_a_space_are_matched_too(self):
        regular, _ = train_ticket.pick_trains([train("自強(3000)193", "09:39"), train("區間快2001", "09:45")])
        self.assertEqual(self.names(regular), ["自強(3000)193"])


class BookingRecordTest(TrainTicketTestCase):
    def test_nothing_recorded_yet(self):
        self.assertIsNone(train_ticket.recorded_booking(date(2026, 12, 26)))

    def test_a_booking_is_found_again_for_the_same_date_only(self):
        train_ticket.record_booking(date(2026, 12, 26), train("自強(3000) 116", "10:00"), "1234567")
        found = train_ticket.recorded_booking(date(2026, 12, 26))
        self.assertIn("自強(3000) 116", found)
        self.assertIn("code 1234567", found)
        self.assertIsNone(train_ticket.recorded_booking(date(2026, 12, 27)))

    def test_a_missing_booking_code_is_recorded_as_unknown(self):
        train_ticket.record_booking(date(2026, 12, 26), train("自強(3000) 116", "10:00"), None)
        self.assertIn("code unknown", train_ticket.recorded_booking(date(2026, 12, 26)))


class IdNumberTest(TrainTicketTestCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop(train_ticket.ID_ENV_VAR, None)

    def test_nothing_saved_means_an_empty_id_number(self):
        self.assertEqual(train_ticket.read_id_number(), "")

    def test_an_id_number_typed_in_the_window_is_saved_and_read_back(self):
        train_ticket.write_id_file("A123456789")
        self.assertEqual(train_ticket.read_id_file(), "A123456789")
        self.assertEqual(train_ticket.read_id_number(), "A123456789")

    def test_clearing_the_field_removes_the_saved_id_number(self):
        train_ticket.write_id_file("A123456789")
        train_ticket.write_id_file("")
        self.assertFalse(os.path.exists(train_ticket.ID_FILE))
        self.assertEqual(train_ticket.read_id_number(), "")
        train_ticket.write_id_file("")  # clearing twice is not an error

    def test_the_environment_variable_wins_over_the_file(self):
        train_ticket.write_id_file("A123456789")
        os.environ[train_ticket.ID_ENV_VAR] = "B223456789"
        self.assertEqual(train_ticket.read_id_number(), "B223456789")
        self.assertEqual(train_ticket.read_id_file(), "A123456789")

    def test_a_file_saved_by_notepad_with_a_byte_order_mark_is_read(self):
        os.makedirs(os.path.dirname(train_ticket.ID_FILE))
        with open(train_ticket.ID_FILE, "w", encoding="utf-8-sig") as file:
            file.write("A123456789\n\n")
        self.assertEqual(train_ticket.read_id_file(), "A123456789")

    def test_the_window_explains_a_mistyped_id_number(self):
        self.assertIsNone(settings_window.id_number_problem(""))
        self.assertIsNone(settings_window.id_number_problem("A123456789"))
        for mistyped in ("A12345678", "1234567890", "a123456789", "A1234567890"):
            with self.subTest(mistyped=mistyped):
                self.assertIsInstance(settings_window.id_number_problem(mistyped), str)


class HideIdNumbersTest(unittest.TestCase):
    def test_id_and_passport_numbers_are_hidden(self):
        for secret in ("A123456789", "AB12345678", "D223456789"):
            with self.subTest(secret=secret):
                hidden = train_ticket.hide_id_numbers("身分證字號 %s 訂票" % secret)
                self.assertNotIn(secret, hidden)
                self.assertIn("**********", hidden)

    def test_ordinary_text_is_left_alone(self):
        text = "2026/12/26 自強(3000) 116 臺北 09:30 訂票代碼 1234567"
        self.assertEqual(train_ticket.hide_id_numbers(text), text)


class StationsTest(unittest.TestCase):
    def test_every_station_is_a_code_and_a_name(self):
        for station in stations.STATIONS:
            self.assertRegex(station, r"^\d{4}-[^\s-]+$")

    def test_no_station_is_listed_twice(self):
        codes = [station.split("-")[0] for station in stations.STATIONS]
        self.assertEqual(len(set(codes)), len(codes))
        self.assertEqual(len(set(settings_window.NAMES)), len(settings_window.NAMES))

    def test_the_default_stations_are_in_the_list(self):
        self.assertIn(train_ticket.START_STATION, stations.STATIONS)
        self.assertIn(train_ticket.END_STATION, stations.STATIONS)

    def test_typing_the_common_spelling_finds_the_station(self):
        self.assertEqual(settings_window.STATION_OF[settings_window.same_name(" 台北 ")], "1000-臺北")


class SettingsWindowChoicesTest(TrainTicketTestCase):
    def test_everything_the_window_offers_is_accepted_by_the_script(self):
        for time_of_day in settings_window.TIMES:
            self.assertTrue(re.fullmatch(r"([01]\d|2[0-3]):(00|30)|23:59", time_of_day), time_of_day)
        for train_type in settings_window.TRAIN_TYPES.values():
            train_ticket.check_settings({**self.settings_before, "train_type": train_type})
        self.assertEqual(settings_window.MAX_TICKETS, train_ticket.MAX_TICKETS)
        self.assertEqual(len(settings_window.WEEKDAYS), 7)


if __name__ == "__main__":
    unittest.main()
