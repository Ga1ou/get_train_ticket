/* Prints what the phone page works out, as JSON, so tests/test_web_page.py can compare it
   with train_ticket.py. It loads the same two files the page loads: docs/data.js and docs/booking.js.

       node tests/web_values.js < questions.json

   The questions (JSON on standard input):
     moments   ["2026-12-31T23:59:30", ...]   times on the clock, local time
     openAts   ["", "00:00", ...]             "" books right away
     seconds   [7509, 0.2, ...]               for the countdown text
     typed     ["台北", ...]                   what a person types to find a station
     choices   [{choice: {...}, rideDay: "2027-01-30"}, ...] */
"use strict";

var path = require("path");
var docs = path.join(__dirname, "..", "docs");
var data = require(path.join(docs, "data.js"));
var Booking = require(path.join(docs, "booking.js"));

function pad(number) {
  return (number < 10 ? "0" : "") + number;
}

/* "2026-12-31T23:59:30" as a moment in local time. */
function moment(text) {
  var part = text.split(/[-T:]/).map(Number);
  return new Date(part[0], part[1] - 1, part[2], part[3], part[4], part[5] || 0, 0);
}

function momentText(value) {
  return Booking.isoDate(value) + "T" + pad(value.getHours()) + ":" + pad(value.getMinutes()) + ":" + pad(value.getSeconds());
}

/* "2027-01-30" as a day: noon, local time. */
function day(text) {
  return Booking.dayOf(moment(text + "T12:00:00"));
}

var chunks = [];
process.stdin.on("data", function (chunk) {
  chunks.push(chunk);
});
process.stdin.on("end", function () {
  var asked = JSON.parse(Buffer.concat(chunks).toString("utf8"));
  var weekdays = [0, 1, 2, 3, 4, 5, 6];

  var answers = {
    data: data,
    moments: asked.moments.map(function (text) {
      var now = moment(text);
      var today = Booking.dayOf(now);
      var perOpenAt = {};
      asked.openAts.forEach(function (openAt) {
        perOpenAt[openAt] = {
          opening: momentText(Booking.opening(now, openAt)),
          rideDays: weekdays.map(function (weekday) {
            return Booking.isoDate(Booking.rideDayAtOpening(now, weekday, openAt, data));
          })
        };
      });
      return {
        moment: text,
        today: Booking.isoDate(today),
        weekday: Booking.weekday(today),
        slashDate: Booking.slashDate(today),
        dayText: Booking.dayText(today),
        latest: weekdays.map(function (weekday) {
          return Booking.isoDate(Booking.latestBookableRideDay(today, weekday, data));
        }),
        openAts: perOpenAt
      };
    }),
    countdown: asked.seconds.map(Booking.countdownText),
    typed: asked.typed.map(function (text) {
      return { sameName: Booking.sameName(text), found: Booking.findStations(data.stations, text) };
    }),
    names: data.stations.map(Booking.stationName),
    ownName: data.stations.map(function (station) {
      return Booking.findStations(data.stations, Booking.stationName(station))[0];
    }),
    choices: asked.choices.map(function (each) {
      var rideDay = day(each.rideDay);
      return {
        problem: Booking.problem(each.choice),
        rows: Booking.whatToFillIn(each.choice, rideDay),
        sheet: Booking.cheatSheet(each.choice, rideDay, data.bookingUrl)
      };
    })
  };
  process.stdout.write(JSON.stringify(answers));
});
