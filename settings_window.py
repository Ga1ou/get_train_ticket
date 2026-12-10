"""The two windows a person sees.

- The settings window: a person picks the route and how to book before the script starts.
  train_ticket.py opens it when the script runs as an .exe, or with --setup.
- The cheat sheet: a small window that stays on top of the person's own browser and says
  what to fill in on the booking page. It is used when the person books by themselves.
"""
import math
import re
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from stations import STATIONS

WEEKDAYS = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]  # index is date.weekday()
TIMES = ["%02d:%02d" % (hour, minute) for hour in range(24) for minute in (0, 30)] + ["23:59"]
# Shown text -> the value kept in settings.ini. The six types are the ones on the railway's booking page.
TRAIN_TYPES = {"自強(3000)": "自強(3000)", "太魯閣": "太魯閣", "普悠瑪": "普悠瑪", "自強": "自強", "莒光": "莒光",
               "復興": "復興", "不限車種": ""}
MAX_TICKETS = 6  # the most tickets the railway sells in one booking

# How to book: the value kept in settings.ini -> the sentence the person chooses.
MODE_TEXTS = {"chrome": "程式開 Chrome 幫我填好，我只打驗證碼",
              "own_browser": "開我平常用的瀏覽器，旁邊放一張小抄，我自己填"}
OPEN_NOW = "現在"
OPEN_TIMES = [OPEN_NOW] + TIMES[:-1]  # when to open the booking page in the person's own browser

NAMES = [station.split("-", 1)[1] for station in STATIONS]
STATION_OF = dict(zip(NAMES, STATIONS))

PAPER, INK, MUTED, CLAY, SAND, CARD = "#F5F0E6", "#26231E", "#6B655A", "#C96442", "#EBE3D3", "#FBF8F1"
FONT = "Microsoft JhengHei UI"
TEXT, LABEL, SMALL = (FONT, 14), (FONT, 13), (FONT, 11)  # large, for people who do not like small print


def same_name(text):
    """The railway writes 臺, most people type 台."""
    return text.strip().replace("台", "臺")


def id_number_problem(id_number):
    """What is wrong with the ID number, as a sentence for the person, or None. Empty is fine."""
    if id_number and not re.fullmatch(r"[A-Z][0-9A-Z]\d{8}", id_number):
        return "身分證字號要是 1 個英文字母加 9 個數字，例如 A123456789。\n不想存的話請把這一格清空。"
    return None


def masked(id_number):
    """The ID number with the middle hidden, for showing on the screen: A12****789."""
    if len(id_number) <= 6:
        return "*" * len(id_number)
    return id_number[:3] + "*" * (len(id_number) - 6) + id_number[-3:]


def countdown_text(seconds):
    """How long is left, the way a person says it. Rounded up, so it never says 0 too early."""
    hours, rest = divmod(max(0, math.ceil(seconds)), 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return "%d 小時 %02d 分 %02d 秒" % (hours, minutes, seconds)
    if minutes:
        return "%d 分 %02d 秒" % (minutes, seconds)
    return "%d 秒" % seconds


class StationBox(ttk.Combobox):
    """A station list that narrows down while the person types part of a name."""

    def __init__(self, parent, station):
        self.text = tk.StringVar(value=station.split("-", 1)[1])
        super().__init__(parent, textvariable=self.text, values=NAMES, height=12, width=11, font=TEXT)
        self.bind("<KeyRelease>", self.narrow_down)

    def narrow_down(self, event):
        if event.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
            return
        typed = same_name(self.text.get())
        self["values"] = [name for name in NAMES if typed in name] or NAMES

    def station(self):
        """The chosen station as "code-name", or None when the text is not a station name."""
        return STATION_OF.get(same_name(self.text.get()))


def ask_settings(settings, ride_day_for, id_number="", dry_run=False):
    """Show the window. Returns {"settings", "id_number", "dry_run"}, or None when the person cancels.

    settings: the values to start with, in the shape train_ticket.current_settings() returns.
    ride_day_for: a function from a weekday number, and the time the booking page opens
        ("" for right away), to the date that would be booked.
    id_number: the ID number saved on this computer, or an empty string.
    """
    answer = {}
    window = tk.Tk()
    window.title("台鐵訂票小幫手")
    window.configure(bg=PAPER)
    window.resizable(False, False)
    ttk.Style(window).configure("TCombobox", padding=5)
    window.option_add("*TCombobox*Listbox.font", TEXT)

    # A coloured band on top, then three cards.
    band = tk.Frame(window, bg=CLAY)
    band.pack(fill="x")
    tk.Label(band, text="台鐵訂票小幫手", bg=CLAY, fg=PAPER, font=(FONT, 22, "bold")).pack(
        anchor="w", padx=28, pady=(10, 0))
    tk.Label(band, text="選好按「開始」。選過的會記住，下次不用重選。", bg=CLAY, fg=PAPER,
             font=SMALL).pack(anchor="w", padx=28, pady=(0, 8))

    def card(title, note):
        heading = tk.Frame(window, bg=PAPER)
        heading.pack(anchor="w", padx=28, pady=(10, 4))
        tk.Label(heading, text=title, bg=PAPER, fg=INK, font=(FONT, 15, "bold")).pack(side="left")
        tk.Label(heading, text=note, bg=PAPER, fg=MUTED, font=SMALL).pack(side="left", padx=(12, 0), pady=(4, 0))
        frame = tk.Frame(window, bg=CARD, highlightbackground=SAND, highlightthickness=2)
        frame.pack(fill="x", padx=28)
        return frame

    def label(frame, text, row, column):
        tk.Label(frame, text=text, bg=CARD, fg=INK, font=LABEL).grid(
            row=row, column=column, sticky="e", padx=(18, 8), pady=5)

    def choice(frame, values, current, row, column, width=11):
        box = ttk.Combobox(frame, values=values, state="readonly", width=width, font=TEXT)
        box.set(current)
        box.grid(row=row, column=column, sticky="w", pady=5, padx=(0, 18 if column == 3 else 0))
        return box

    trip = card("1　要搭哪一班", "站名可以只打一兩個字")
    label(trip, "出發站", 0, 0)
    start_box = StationBox(trip, settings["start_station"])
    start_box.grid(row=0, column=1, sticky="w", pady=5)
    label(trip, "抵達站", 0, 2)
    end_box = StationBox(trip, settings["end_station"])
    end_box.grid(row=0, column=3, sticky="w", pady=5, padx=(0, 18))
    label(trip, "出發時間從", 1, 0)
    from_box = choice(trip, TIMES[:-1], settings["window_start"], 1, 1)
    label(trip, "到（不含）", 1, 2)
    until_box = choice(trip, TIMES[1:], settings["window_end"], 1, 3)
    label(trip, "星期幾搭車", 2, 0)
    weekday_box = choice(trip, WEEKDAYS, WEEKDAYS[settings["ride_weekday"]], 2, 1)
    label(trip, "張數", 2, 2)
    tickets_box = choice(trip, [str(count) for count in range(1, MAX_TICKETS + 1)], str(settings["tickets"]), 2, 3)
    label(trip, "車種", 3, 0)
    shown_type = next((shown for shown, start in TRAIN_TYPES.items() if start == settings["train_type"]),
                      "自強(3000)")
    type_box = choice(trip, list(TRAIN_TYPES), shown_type, 3, 1)

    person = card("2　訂票人", "只存在這台電腦，可以留空")
    label(person, "身分證字號", 0, 0)
    id_box = tk.Entry(person, font=TEXT, width=14, relief="solid", bd=1)
    id_box.insert(0, id_number)
    id_box.grid(row=0, column=1, sticky="w", pady=5, padx=(0, 18), ipady=3)

    how = card("3　怎麼訂", "兩種都是你自己看圖打驗證碼")
    mode = tk.StringVar(value=settings["mode"])
    for row, (value, text) in enumerate(MODE_TEXTS.items()):
        tk.Radiobutton(how, text=text, variable=mode, value=value, command=lambda: show_summary(), bg=CARD, fg=INK,
                       activebackground=CARD, selectcolor=CARD, font=LABEL, anchor="w", cursor="hand2").grid(
            row=row, column=0, columnspan=2, sticky="w", padx=(12, 18), pady=(4 if row == 0 else 0, 0))
    tk.Label(how, text="幾點打開網頁", bg=CARD, fg=INK, font=LABEL).grid(
        row=len(MODE_TEXTS), column=0, sticky="e", padx=(44, 8), pady=5)
    open_box = ttk.Combobox(how, values=OPEN_TIMES, state="readonly", width=8, font=TEXT)
    open_box.set(settings["open_at"] or OPEN_NOW)
    open_box.grid(row=len(MODE_TEXTS), column=1, sticky="w", pady=5, padx=(0, 18))

    try_only = tk.BooleanVar(value=dry_run)

    # What the choices above come to.
    summary = tk.Label(window, bg=SAND, fg=INK, font=SMALL, justify="left", anchor="w", padx=14, pady=8)
    summary.pack(fill="x", padx=28, pady=(10, 0))
    try_box = tk.Checkbutton(window, text="只試填，不要真的送出訂票", variable=try_only, command=lambda: show_summary(),
                             bg=PAPER, fg=INK, activebackground=PAPER, selectcolor=PAPER, font=LABEL)
    try_box.pack(anchor="w", padx=24, pady=(6, 0))

    def chosen_open_at():
        return "" if open_box.get() == OPEN_NOW else open_box.get()

    def show_summary(*_):
        weekday = weekday_box.current()
        own_browser = mode.get() == "own_browser"
        open_at = chosen_open_at() if own_browser else ""
        ride_day = ride_day_for(weekday, open_at)
        # The time only matters in the person's own browser, and nothing is sent for them there.
        open_box.configure(state="readonly" if own_browser else "disabled")
        try_box.configure(state="disabled" if own_browser else "normal")
        if own_browser and open_at:
            what_happens = "%s 會打開台鐵訂票網頁。在那之前小抄留在螢幕上倒數，不要關掉它。" % open_at
        elif own_browser:
            what_happens = "按「開始」就打開台鐵訂票網頁，旁邊出現一張小抄。訂票由你自己按。"
        elif try_only.get():
            what_happens = "只把訂票表單填好，不會送出。"
        elif id_box.get().strip():
            what_happens = "有填身分證字號：表單填好後會直接送出訂票。"
        else:
            what_happens = "沒填身分證字號：表單填好後，你自己輸入並按「訂票」。"
        summary.configure(text="乘車日：%s（%s），%s開賣的最後一個%s\n%s" % (
            ride_day.strftime("%Y/%m/%d"), WEEKDAYS[weekday], "到時候" if open_at else "目前", WEEKDAYS[weekday],
            what_happens))

    weekday_box.bind("<<ComboboxSelected>>", show_summary)
    open_box.bind("<<ComboboxSelected>>", show_summary)
    id_box.bind("<KeyRelease>", show_summary)
    show_summary()

    def start():
        start_station, end_station = start_box.station(), end_box.station()
        typed_id = id_box.get().strip().upper()
        if not start_station or not end_station:
            messagebox.showwarning("站名不對", "請從清單選一個車站。\n可以只打一兩個字，清單會自動縮小。", parent=window)
            return
        if start_station == end_station:
            messagebox.showwarning("站名不對", "出發站和抵達站不能一樣。", parent=window)
            return
        if from_box.get() >= until_box.get():
            messagebox.showwarning("時間不對", "「出發時間從」要早於「到」。", parent=window)
            return
        problem = id_number_problem(typed_id)
        if problem:
            messagebox.showwarning("身分證字號看起來不對", problem, parent=window)
            return
        answer["settings"] = {
            "start_station": start_station,
            "end_station": end_station,
            "window_start": from_box.get(),
            "window_end": until_box.get(),
            "train_type": TRAIN_TYPES[type_box.get()],
            "tickets": int(tickets_box.get()),
            "ride_weekday": weekday_box.current(),
            "mode": mode.get(),
            "open_at": chosen_open_at(),
        }
        answer["id_number"] = typed_id
        answer["dry_run"] = try_only.get()
        window.destroy()

    buttons = tk.Frame(window, bg=PAPER)
    buttons.pack(anchor="e", padx=28, pady=(8, 14))
    tk.Button(buttons, text="取消", command=window.destroy, font=TEXT, bg=SAND, fg=INK, relief="flat",
              activebackground=SAND, padx=22, pady=6, cursor="hand2").pack(side="left", padx=(0, 12))
    tk.Button(buttons, text="開始", command=start, font=(FONT, 14, "bold"), bg=CLAY, fg=PAPER, relief="flat",
              activebackground=INK, activeforeground=PAPER, padx=34, pady=6, cursor="hand2").pack(side="left")
    window.bind("<Return>", lambda event: start())
    window.bind("<Escape>", lambda event: window.destroy())

    # Open in the middle of the screen, in front of the other windows.
    window.update_idletasks()
    window.geometry("+%d+%d" % ((window.winfo_screenwidth() - window.winfo_width()) // 2,
                                max(10, (window.winfo_screenheight() - window.winfo_height()) // 4)))
    window.lift()
    window.attributes("-topmost", True)
    window.after(300, lambda: window.attributes("-topmost", False))
    window.mainloop()
    return answer or None


def show_cheat_sheet(rows, id_number, opens_at, open_page, earlier_booking=None):
    """A small window that stays on top of the browser: what to fill in, with copy buttons.

    rows: (name on the page, what to choose, text to copy or None) for each field, top to bottom.
    id_number: the ID number saved on this computer, or an empty string.
    opens_at: the moment to open the booking page (a datetime), or None to open it right away.
    open_page: the function that opens the booking page in the person's browser. Returns True when it did.
    earlier_booking: the record of a booking the script already made for this date, or None.
    Returns True when the booking page was opened.
    """
    opened = {"page": False}
    window = tk.Tk()
    window.title("台鐵訂票小抄")
    window.configure(bg=PAPER)
    window.resizable(False, False)

    band = tk.Frame(window, bg=CLAY)
    band.pack(fill="x")
    tk.Label(band, text="訂票小抄", bg=CLAY, fg=PAPER, font=(FONT, 17, "bold")).pack(side="left", padx=(22, 12), pady=7)
    tk.Label(band, text="照順序在台鐵網頁上做", bg=CLAY, fg=PAPER, font=SMALL).pack(side="left", pady=(6, 0))

    # Says whether the page is open yet, and counts down when it is not.
    strip = tk.Frame(window, bg=SAND)
    strip.pack(fill="x")
    status = tk.Label(strip, bg=SAND, fg=INK, font=LABEL, justify="left", anchor="w")
    status.pack(side="left", padx=(22, 12), pady=6)
    open_button = tk.Button(strip, text="現在就開", font=LABEL, bg=CLAY, fg=PAPER, relief="flat", activebackground=INK,
                            activeforeground=PAPER, padx=12, pady=0, cursor="hand2")
    open_button.pack(side="right", padx=(0, 22), pady=6)

    def open_now():
        opened["tried"] = True
        if open_page():
            opened["page"] = True
            status.configure(text="訂票網頁已經打開，照下面做。")
            open_button.configure(text="再開一次")
        else:
            status.configure(text="打不開瀏覽器。請自己開台鐵的個人訂票網頁。")

    def count_down(first=False):
        if opened.get("tried"):
            return  # the person pressed 現在就開
        left = (opens_at - datetime.now()).total_seconds()
        if left <= 0 and not first:
            open_now()
            return
        status.configure(text="%s 自動打開訂票網頁\n還有 %s" % (opens_at.strftime("%H:%M"), countdown_text(left)))
        opened["timer"] = window.after(200, count_down)

    def close():
        # A countdown that is still running must not fire into a window that is gone.
        if opened.get("timer"):
            window.after_cancel(opened["timer"])
        window.destroy()

    open_button.configure(command=open_now)
    window.protocol("WM_DELETE_WINDOW", close)

    def step(number, title, with_card=True):
        tk.Label(window, text="%s　%s" % (number, title), bg=PAPER, fg=INK, font=(FONT, 13, "bold")).pack(
            anchor="w", padx=22, pady=(7, 2))
        if not with_card:
            return None
        frame = tk.Frame(window, bg=CARD, highlightbackground=SAND, highlightthickness=2)
        frame.pack(fill="x", padx=22)
        return frame

    def line(frame, name, value, row, copy=None):
        tk.Label(frame, text=name, bg=CARD, fg=MUTED, font=LABEL).grid(row=row, column=0, sticky="e", padx=(14, 8), pady=1)
        tk.Label(frame, text=value, bg=CARD, fg=INK, font=(FONT, 15, "bold")).grid(
            row=row, column=1, sticky="w", padx=(0, 14), pady=1)
        if copy:
            button = tk.Button(frame, text="複製", font=LABEL, bg=SAND, fg=INK, relief="flat", activebackground=CLAY,
                               activeforeground=PAPER, padx=14, pady=0, cursor="hand2")

            def copy_value():
                window.clipboard_clear()
                window.clipboard_append(copy)
                window.update()  # keeps the text on the clipboard
                button.configure(text="已複製", bg=CLAY, fg=PAPER)
                button.after(1500, lambda: button.configure(text="複製", bg=SAND, fg=INK))

            button.configure(command=copy_value)
            button.grid(row=row, column=2, padx=(0, 14), pady=2)

    if earlier_booking:
        tk.Label(window, text="這一天程式已經訂過一張：%s" % earlier_booking, bg=PAPER, fg=CLAY, font=SMALL,
                 justify="left", wraplength=400).pack(anchor="w", padx=22, pady=(6, 0))

    fill_in = step("①", "在網頁上由上往下填")
    if id_number:
        line(fill_in, "身分證字號", masked(id_number), 0, copy=id_number)
    else:
        line(fill_in, "身分證字號", "自己輸入", 0)
    for row, (name, value, copy) in enumerate(rows, start=1):
        line(fill_in, name, value, row, copy=copy)
    tk.Label(fill_in, bg=CARD, fg=INK, font=SMALL, justify="left",
             text="按「複製」，到網頁的欄位上按一下，再按 Ctrl + V 貼上。").grid(
        row=len(rows) + 1, column=0, columnspan=3, sticky="w", padx=14, pady=4)

    step("②", "有出現驗證碼圖片，就照圖片輸入", with_card=False)
    step("③", "按「訂票」：訂到這個時段第一班有位子的車", with_card=False)
    step("④", "記下訂票代碼，在期限內付款", with_card=False)
    tk.Label(window, text="不搭要記得取消。一個月內 6 次訂了沒付款，會被停權 1 個月。", bg=PAPER, fg=MUTED,
             font=SMALL).pack(anchor="w", padx=22, pady=(2, 0))

    tk.Button(window, text="訂好了，關閉小抄", command=close, font=TEXT, bg=CLAY, fg=PAPER, relief="flat",
              activebackground=INK, activeforeground=PAPER, padx=22, pady=5, cursor="hand2").pack(
        anchor="e", padx=22, pady=(8, 12))

    # The page opens after the sheet is on the screen, so the sheet ends up on top of the browser.
    if opens_at:
        count_down(first=True)
    else:
        status.configure(text="正在打開訂票網頁…")
        window.after(300, open_now)

    # Sit at the right edge of the screen, on top of the browser.
    window.update_idletasks()
    window.geometry("+%d+%d" % (window.winfo_screenwidth() - window.winfo_width() - 30, 20))
    window.attributes("-topmost", True)
    window.mainloop()
    return opened["page"]
