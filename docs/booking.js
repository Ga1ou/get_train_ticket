/* The rules of the phone page: which day gets booked, and what the cheat sheet says.

   These are the rules of train_ticket.py, written again in JavaScript because a phone
   cannot run the Python script. tests/test_web_page.py runs this file with Node and
   compares its answers with the Python script, so the two cannot drift apart unnoticed.

   A "day" is a Date at noon, local time. A "moment" is a Date with its real time. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.Booking = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var WEEKDAYS = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"];  // Monday first, as in Python

  function pad(number) {
    return (number < 10 ? "0" : "") + number;
  }

  // ---- Days ------------------------------------------------------------------------

  function atNoon(year, month, dayOfMonth) {
    return new Date(year, month, dayOfMonth, 12, 0, 0, 0);
  }

  /* The day a moment falls on. */
  function dayOf(moment) {
    return atNoon(moment.getFullYear(), moment.getMonth(), moment.getDate());
  }

  function addDays(day, count) {
    return atNoon(day.getFullYear(), day.getMonth(), day.getDate() + count);
  }

  /* Monday is 0 and Sunday is 6, the way Python counts. */
  function weekday(day) {
    return (day.getDay() + 6) % 7;
  }

  function isoDate(day) {
    return day.getFullYear() + "-" + pad(day.getMonth() + 1) + "-" + pad(day.getDate());
  }

  /* 2027/01/30: the way the railway's page writes a date. */
  function slashDate(day) {
    return day.getFullYear() + "/" + pad(day.getMonth() + 1) + "/" + pad(day.getDate());
  }

  function dayText(day) {
    return slashDate(day) + "（" + WEEKDAYS[weekday(day)] + "）";
  }

  /* The latest day of the wanted weekday whose tickets are already on sale on the given day.
     rules: daysAhead, friday and fridayExtraDays from data.js. */
  function latestBookableRideDay(today, wantedWeekday, rules) {
    var daysAhead = rules.daysAhead + (weekday(today) === rules.friday ? rules.fridayExtraDays : 0);
    var lastDayOnSale = addDays(today, daysAhead);
    return addDays(lastDayOnSale, -((weekday(lastDayOnSale) - wantedWeekday + 7) % 7));
  }

  /* The next moment the clock shows timeOfDay ("HH:MM"). The minute that is running counts. */
  function nextTime(now, timeOfDay) {
    var parts = timeOfDay.split(":");
    var hour = Number(parts[0]);
    var minute = Number(parts[1]);
    var moment = new Date(now.getFullYear(), now.getMonth(), now.getDate(), hour, minute, 0, 0);
    if (now.getTime() < moment.getTime() + 60000) {
      return moment;
    }
    return new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, hour, minute, 0, 0);
  }

  /* When the person means to book: right away (openAt is ""), or the next time the clock shows openAt. */
  function opening(now, openAt) {
    return openAt ? nextTime(now, openAt) : now;
  }

  /* The ride day: the latest wanted weekday on sale on the day the person books.
     Waiting for 00:00 books on the next day, when one more day is on sale. */
  function rideDayAtOpening(now, wantedWeekday, openAt, rules) {
    return latestBookableRideDay(dayOf(opening(now, openAt)), wantedWeekday, rules);
  }

  /* How long is left, the way a person says it. Rounded up, so it never says 0 too early. */
  function countdownText(seconds) {
    var whole = Math.max(0, Math.ceil(seconds));
    var hours = Math.floor(whole / 3600);
    var minutes = Math.floor((whole % 3600) / 60);
    var rest = whole % 60;
    if (hours) {
      return hours + " 小時 " + pad(minutes) + " 分 " + pad(rest) + " 秒";
    }
    if (minutes) {
      return minutes + " 分 " + pad(rest) + " 秒";
    }
    return rest + " 秒";
  }

  // ---- Stations ----------------------------------------------------------------------

  /* The railway writes 臺, most people type 台. */
  function sameName(text) {
    return text.trim().replace(/台/g, "臺");
  }

  /* "1000-臺北" is how the railway's page wants a station; 臺北 is what people read. */
  function stationName(station) {
    return station.slice(station.indexOf("-") + 1);
  }

  /* The stations whose name holds what was typed: the exact name first, then the names that
     start with it, then the rest, each in the railway's order. Nothing typed gives them all. */
  function findStations(stations, typed) {
    var wanted = sameName(typed);
    if (!wanted) {
      return stations.slice();
    }
    var exact = [];
    var starting = [];
    var holding = [];
    stations.forEach(function (station) {
      var name = stationName(station);
      if (name === wanted) {
        exact.push(station);
      } else if (name.indexOf(wanted) === 0) {
        starting.push(station);
      } else if (name.indexOf(wanted) !== -1) {
        holding.push(station);
      }
    });
    return exact.concat(starting, holding);
  }

  // ---- The choice -----------------------------------------------------------------------
  // choice: startStation, endStation ("1000-臺北"), rideWeekday (0-6), openAt ("" or "HH:MM"),
  //         windowStart, windowEnd ("HH:MM"), trainType ("" takes any), tickets.

  /* What is wrong with the choice, as a sentence for the person, or "" when it can be used. */
  function problem(choice) {
    if (choice.startStation === choice.endStation) {
      return "出發站和抵達站不能一樣。";
    }
    if (choice.windowStart >= choice.windowEnd) {
      return "「最早」的時間要比「最晚」早。";
    }
    return "";
  }

  /* The fields of the railway's 快速 booking page, top to bottom, without the ID number.
     Each one: the name on the page, what to choose, and the text worth copying ("" for none).
     The station boxes take "code-name", which is also what the page shows after a choice. */
  function whatToFillIn(choice, rideDay) {
    var day = slashDate(rideDay);
    return [
      { name: "出發站", value: stationName(choice.startStation), copy: choice.startStation },
      { name: "抵達站", value: stationName(choice.endStation), copy: choice.endStation },
      { name: "行程類型", value: "單程", copy: "" },
      { name: "訂票方式", value: "依時段", copy: "" },
      { name: "一般座票數", value: choice.tickets + " 張", copy: "" },
      { name: "日期", value: day, copy: day },
      { name: "時段", value: choice.windowStart + " 到 " + choice.windowEnd, copy: "" },
      { name: "車種", value: choice.trainType || "不用點（不限車種）", copy: "" }
    ];
  }

  /* The cheat sheet: the heading, the button that opens the railway's page, and the steps. */
  function cheatSheet(choice, rideDay, bookingUrl) {
    var idNumber = { name: "身分證字號", value: "自己輸入", copy: "" };
    return {
      route: stationName(choice.startStation) + " → " + stationName(choice.endStation),
      when: dayText(rideDay) + "　" + choice.windowStart + " 到 " + choice.windowEnd,
      action: { label: "打開台鐵訂票頁", href: bookingUrl },
      steps: [
        { title: "按最下面的「打開台鐵訂票頁」", lines: [],
          note: "訂票頁會開在新的分頁。要再看小抄，切回這一頁。" },
        { title: "在台鐵網頁上由上往下填", lines: [idNumber].concat(whatToFillIn(choice, rideDay)),
          note: "有「複製」的可以先按複製，再到台鐵網頁的欄位上長按，選「貼上」。身分證字號這個網頁不存，請自己打。" },
        { title: "有出現驗證碼圖片，就照圖片輸入", lines: [], note: "" },
        { title: "按「訂票」：訂到這個時段第一班有位子的車", lines: [], note: "" },
        { title: "記下訂票代碼，在期限內付款", lines: [],
          note: "不搭要記得取消。一個月內 6 次訂了沒付款，會被停權 1 個月。" }
      ]
    };
  }

  return {
    WEEKDAYS: WEEKDAYS,
    dayOf: dayOf,
    addDays: addDays,
    weekday: weekday,
    isoDate: isoDate,
    slashDate: slashDate,
    dayText: dayText,
    latestBookableRideDay: latestBookableRideDay,
    nextTime: nextTime,
    opening: opening,
    rideDayAtOpening: rideDayAtOpening,
    countdownText: countdownText,
    sameName: sameName,
    stationName: stationName,
    findStations: findStations,
    problem: problem,
    whatToFillIn: whatToFillIn,
    cheatSheet: cheatSheet
  };
});
