/* The phone page: fills the two screens and remembers the last choice on this phone.
   Which day gets booked and what the cheat sheet says comes from booking.js; the stations
   and the other choices come from data.js. Nothing is sent anywhere, and there is no box
   for an ID number: the page only shows what to fill in and a link for the person to tap. */
(function () {
  "use strict";

  var data = self.TICKET_DATA;
  var Booking = self.Booking;

  var CHOICE_KEY = "get_train_ticket.choice";    // localStorage: the route, weekday, times, train type, tickets
  var PRESSED_KEY = "get_train_ticket.pressed";  // sessionStorage: when "next" was pressed, for this visit only
  var SHEET = "#sheet";                          // the address ends with this while the cheat sheet shows
  var CIRCLED = "①②③④⑤⑥";
  var LONG_VALUE = 14;                           // longer values are shown in smaller letters

  function byId(id) {
    return document.getElementById(id);
  }

  var formView = byId("form-view");
  var sheetView = byId("sheet-view");
  var fromBox = byId("from");
  var toBox = byId("to");
  var fromFind = byId("from-find");
  var toFind = byId("to-find");
  var weekdayBox = byId("weekday");
  var openAtBox = byId("open-at");
  var rideDayLine = byId("ride-day");
  var windowStartBox = byId("window-start");
  var windowEndBox = byId("window-end");
  var trainTypeBox = byId("train-type");
  var ticketsBox = byId("tickets");
  var problemLine = byId("problem");
  var statusLine = byId("status");
  var steps = byId("steps");
  var action = byId("action");
  var said = byId("said");

  var cameFromForm = false;  // whether "back" can simply go one page back
  var countdown = null;      // the timer that counts down on the cheat sheet

  function element(tag, className, text) {
    var made = document.createElement(tag);
    if (className) {
      made.className = className;
    }
    if (text !== undefined) {
      made.textContent = text;
    }
    return made;
  }

  function option(value, text) {
    var made = element("option", "", text);
    made.value = value;
    return made;
  }

  // ---- What the phone remembers ----------------------------------------------------
  // A browser in private mode may refuse to store anything; the page then starts from
  // the defaults each time.

  function readStored(storageName, key) {
    try {
      return window[storageName].getItem(key);
    } catch (error) {
      return null;
    }
  }

  function store(storageName, key, value) {
    try {
      window[storageName].setItem(key, value);
    } catch (error) {
      // Nothing to do: the choice is just not remembered.
    }
  }

  function isWholeNumber(value, lowest, highest) {
    return typeof value === "number" && Math.floor(value) === value && value >= lowest && value <= highest;
  }

  function isTrainType(value) {
    return data.trainTypes.some(function (each) {
      return each.value === value;
    });
  }

  /* The last choice on this phone; anything missing or no longer valid falls back to the default. */
  function savedChoice() {
    var choice = {};
    Object.keys(data.defaults).forEach(function (key) {
      choice[key] = data.defaults[key];
    });
    var saved = null;
    try {
      saved = JSON.parse(readStored("localStorage", CHOICE_KEY) || "null");
    } catch (error) {
      saved = null;
    }
    if (saved && typeof saved === "object") {
      ["startStation", "endStation"].forEach(function (key) {
        if (data.stations.indexOf(saved[key]) !== -1) {
          choice[key] = saved[key];
        }
      });
      ["windowStart", "windowEnd"].forEach(function (key) {
        if (data.times.indexOf(saved[key]) !== -1) {
          choice[key] = saved[key];
        }
      });
      if (isWholeNumber(saved.rideWeekday, 0, 6)) {
        choice.rideWeekday = saved.rideWeekday;
      }
      if (saved.openAt === "" || data.openTimes.indexOf(saved.openAt) !== -1) {
        choice.openAt = saved.openAt;
      }
      if (isTrainType(saved.trainType)) {
        choice.trainType = saved.trainType;
      }
      if (isWholeNumber(saved.tickets, 1, data.maxTickets)) {
        choice.tickets = saved.tickets;
      }
    }
    return choice;
  }

  /* What the boxes on the first screen say now. */
  function choiceOnScreen() {
    return {
      startStation: fromBox.value,
      endStation: toBox.value,
      rideWeekday: Number(weekdayBox.value),
      openAt: openAtBox.value,
      windowStart: windowStartBox.value,
      windowEnd: windowEndBox.value,
      trainType: trainTypeBox.value,
      tickets: Number(ticketsBox.value)
    };
  }

  // ---- Screen 1: the choices --------------------------------------------------------

  /* List the stations that match what was typed. Nothing typed lists them all and keeps the choice. */
  function showStations(box, typed, wanted) {
    var found = Booking.findStations(data.stations, typed);
    if (!found.length) {
      // Keep the list as it is: an empty box could not be used.
      said.textContent = "找不到站名有「" + typed.trim() + "」的車站。";
      return false;
    }
    box.textContent = "";
    found.forEach(function (station) {
      box.appendChild(option(station, Booking.stationName(station)));
    });
    box.value = !Booking.sameName(typed) && found.indexOf(wanted) !== -1 ? wanted : found[0];
    return true;
  }

  function watchStation(findBox, box) {
    findBox.addEventListener("input", function () {
      var found = showStations(box, findBox.value, box.value);
      findBox.setAttribute("aria-invalid", String(!found));
      showProblem("");
    });
  }

  /* Under the weekday: the day that will be booked. */
  function showRideDay() {
    var now = new Date();
    var openAt = openAtBox.value;
    var opening = Booking.opening(now, openAt);
    var rideDay = Booking.rideDayAtOpening(now, Number(weekdayBox.value), openAt, data);
    var weekdayName = data.weekdays[Number(weekdayBox.value)];
    var when = "現在";
    if (openAt) {
      when = (Booking.isoDate(Booking.dayOf(opening)) === Booking.isoDate(Booking.dayOf(now)) ? "今天 " : "明天 ")
        + openAt + " ";
    }
    rideDayLine.textContent = "";
    rideDayLine.appendChild(document.createTextNode("會訂 "));
    rideDayLine.appendChild(element("strong", "", Booking.dayText(rideDay)));
    rideDayLine.appendChild(document.createTextNode("：" + when + "買得到的最晚一個" + weekdayName + "。"));
  }

  function showProblem(text) {
    problemLine.textContent = text;
    problemLine.hidden = !text;
  }

  function showForm() {
    var choice = savedChoice();
    var count;
    byId("count").textContent = "共 " + data.stations.length + " 個車站";
    showStations(fromBox, "", choice.startStation);
    showStations(toBox, "", choice.endStation);
    data.weekdays.forEach(function (name, index) {
      weekdayBox.appendChild(option(String(index), name));
    });
    weekdayBox.value = String(choice.rideWeekday);
    openAtBox.appendChild(option("", data.openNow));
    data.openTimes.forEach(function (time) {
      openAtBox.appendChild(option(time, "等到 " + time));
    });
    openAtBox.value = choice.openAt;
    data.times.forEach(function (time) {
      windowStartBox.appendChild(option(time, time));
      windowEndBox.appendChild(option(time, time));
    });
    windowStartBox.value = choice.windowStart;
    windowEndBox.value = choice.windowEnd;
    data.trainTypes.forEach(function (each) {
      trainTypeBox.appendChild(option(each.value, each.text));
    });
    trainTypeBox.value = choice.trainType;
    for (count = 1; count <= data.maxTickets; count += 1) {
      ticketsBox.appendChild(option(String(count), count + " 張"));
    }
    ticketsBox.value = String(choice.tickets);
    showRideDay();
  }

  // ---- Screen 2: the cheat sheet -------------------------------------------------------

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      // Some browsers have the new way but refuse it; try the old way before giving up.
      return navigator.clipboard.writeText(text).catch(function () {
        return copyTextTheOldWay(text);
      });
    }
    return copyTextTheOldWay(text);
  }

  /* For older browsers, and for pages not served over https. */
  function copyTextTheOldWay(text) {
    return new Promise(function (resolve, reject) {
      var area = element("textarea", "quiet");
      area.value = text;
      area.setAttribute("readonly", "");
      document.body.appendChild(area);
      area.select();
      var copied = false;
      try {
        copied = document.execCommand("copy");
      } catch (error) {
        copied = false;
      }
      document.body.removeChild(area);
      if (copied) {
        resolve();
      } else {
        reject(new Error("copy refused"));
      }
    });
  }

  /* text: what goes on the clipboard. shown: the part of the page to select when copying is refused. */
  function copyButton(text, shown) {
    var button = element("button", "small-button", "複製");
    button.type = "button";
    button.addEventListener("click", function () {
      copyText(text).then(function () {
        button.textContent = "已複製";
        button.classList.add("done");
        said.textContent = "已複製：" + text;
        window.setTimeout(function () {
          button.textContent = "複製";
          button.classList.remove("done");
        }, 1500);
      }, function () {
        // The browser would not copy: select the text so the person can copy it by hand.
        var range = document.createRange();
        range.selectNodeContents(shown);
        var selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        button.textContent = "已選取";
        said.textContent = "沒辦法自動複製，文字已選取，請長按選「複製」。";
        window.setTimeout(function () {
          button.textContent = "複製";
        }, 4000);
      });
    });
    return button;
  }

  function showLine(parent, line) {
    var value = element("span", line.value.length > LONG_VALUE ? "value long" : "value", line.value);
    parent.appendChild(element("span", "name", line.name));
    parent.appendChild(value);
    parent.appendChild(line.copy ? copyButton(line.copy, value) : element("span"));
  }

  /* The moment "next" was pressed. A sheet opened straight from its address has none: use now. */
  function pressedAt() {
    var saved = Number(readStored("sessionStorage", PRESSED_KEY));
    return saved > 0 ? new Date(saved) : new Date();
  }

  function stopCountdown() {
    if (countdown !== null) {
      window.clearInterval(countdown);
      countdown = null;
    }
  }

  /* Above the steps, only when the person chose to wait for a time: how long is left. */
  function showStatus(openAt, opening) {
    stopCountdown();
    statusLine.hidden = !openAt;
    if (!openAt) {
      return;
    }
    function tell() {
      var left = (opening.getTime() - Date.now()) / 1000;
      statusLine.textContent = left > 0
        ? openAt + " 再打開訂票頁，還有 " + Booking.countdownText(left) + "。"
        : openAt + " 到了，按最下面的「打開台鐵訂票頁」。";
      if (left <= 0) {
        stopCountdown();
      }
    }
    countdown = window.setInterval(tell, 500);
    tell();
  }

  function showSheet() {
    var choice = choiceOnScreen();
    var opening = Booking.opening(pressedAt(), choice.openAt);
    var rideDay = Booking.latestBookableRideDay(Booking.dayOf(opening), choice.rideWeekday, data);
    var sheet = Booking.cheatSheet(choice, rideDay, data.bookingUrl);

    // The route on one line, the day and the time window on the next.
    var heading = byId("sheet-title");
    heading.textContent = "";
    heading.appendChild(element("strong", "", sheet.route));
    heading.appendChild(element("span", "", sheet.when));
    showStatus(choice.openAt, opening);

    steps.textContent = "";
    sheet.steps.forEach(function (step, index) {
      var title = element("h2", "step");
      title.appendChild(element("span", "", CIRCLED.charAt(index)));
      title.appendChild(element("span", "", step.title));
      steps.appendChild(title);
      if (!step.lines.length && !step.note) {
        return;
      }
      var card = element("section", "card");
      if (step.lines.length) {
        var lines = element("div", "lines");
        step.lines.forEach(function (line) {
          showLine(lines, line);
        });
        card.appendChild(lines);
      }
      if (step.note) {
        card.appendChild(element("p", "note", step.note));
      }
      steps.appendChild(card);
    });

    // The railway's page opens in a new tab, so the sheet stays here.
    action.textContent = sheet.action.label;
    action.href = sheet.action.href;
    action.target = "_blank";
    action.rel = "noopener noreferrer";
  }

  // ---- Which screen shows -------------------------------------------------------------
  // The cheat sheet has its own address (…#sheet), so the phone's back button returns to
  // the choices, and reloading the page keeps the sheet.

  function showScreen() {
    var onSheet = location.hash === SHEET;
    if (onSheet && Booking.problem(choiceOnScreen())) {
      // Opened straight on the sheet with a choice that cannot be used: show the choices instead.
      history.replaceState(null, "", location.pathname + location.search);
      onSheet = false;
    }
    if (onSheet) {
      showSheet();
    } else {
      stopCountdown();
      showRideDay();
    }
    formView.hidden = onSheet;
    sheetView.hidden = !onSheet;
    document.title = onSheet ? "訂票小抄｜台鐵訂票小幫手" : "台鐵訂票小幫手";
    window.scrollTo(0, 0);
    (onSheet ? sheetView : formView).querySelector("h1").focus({ preventScroll: true });
  }

  watchStation(fromFind, fromBox);
  watchStation(toFind, toBox);
  weekdayBox.addEventListener("change", showRideDay);
  openAtBox.addEventListener("change", showRideDay);
  [fromBox, toBox, windowStartBox, windowEndBox].forEach(function (box) {
    box.addEventListener("change", function () {
      showProblem("");
    });
  });

  byId("swap").addEventListener("click", function () {
    var start = fromBox.value;
    var end = toBox.value;
    fromFind.value = "";
    toFind.value = "";
    showStations(fromBox, "", end);
    showStations(toBox, "", start);
    showProblem("");
    said.textContent = "已對調：" + Booking.stationName(end) + " 到 " + Booking.stationName(start);
  });

  byId("next").addEventListener("click", function () {
    var choice = choiceOnScreen();
    var problem = Booking.problem(choice);
    showProblem(problem);
    if (problem) {
      problemLine.scrollIntoView({ block: "center" });
      return;
    }
    store("localStorage", CHOICE_KEY, JSON.stringify(choice));
    store("sessionStorage", PRESSED_KEY, String(Date.now()));
    cameFromForm = true;
    location.hash = SHEET;
  });

  byId("back").addEventListener("click", function () {
    if (cameFromForm) {
      history.back();
    } else {
      // The page was opened straight on the sheet: there is no earlier page to go back to.
      history.replaceState(null, "", location.pathname + location.search);
      showScreen();
    }
  });

  window.addEventListener("hashchange", showScreen);
  document.addEventListener("visibilitychange", function () {
    // A page left open overnight still shows yesterday's answer: work the day out again.
    if (!document.hidden && location.hash !== SHEET) {
      showRideDay();
    }
  });

  showForm();
  showScreen();
})();
