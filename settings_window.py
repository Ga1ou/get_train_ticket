"""The settings window: a person picks the route here before the script starts.

train_ticket.py opens it when the script runs as an .exe, or with --setup.
"""
import re
import tkinter as tk
from tkinter import messagebox, ttk

from stations import STATIONS

WEEKDAYS = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]  # index is date.weekday()
TIMES = ["%02d:%02d" % (hour, minute) for hour in range(24) for minute in (0, 30)] + ["23:59"]
TRAIN_TYPES = {"自強(3000)": "自強(3000)", "不限車種": ""}  # shown text -> start of the train name
MAX_TICKETS = 6  # the most tickets the railway sells in one booking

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
    ride_day_for: a function from a weekday number to the date that would be booked.
    id_number: the ID number saved on this computer, or an empty string.
    """
    answer = {}
    window = tk.Tk()
    window.title("台鐵訂票小幫手")
    window.configure(bg=PAPER)
    window.resizable(False, False)
    ttk.Style(window).configure("TCombobox", padding=5)
    window.option_add("*TCombobox*Listbox.font", TEXT)

    # A coloured band on top, then two cards.
    band = tk.Frame(window, bg=CLAY)
    band.pack(fill="x")
    tk.Label(band, text="台鐵訂票小幫手", bg=CLAY, fg=PAPER, font=(FONT, 22, "bold")).pack(
        anchor="w", padx=28, pady=(12, 0))
    tk.Label(band, text="選好按「開始」，Chrome 會自己打開並把表單填好。選過的會記住。", bg=CLAY, fg=PAPER,
             font=SMALL).pack(anchor="w", padx=28, pady=(0, 10))

    def card(title, note):
        heading = tk.Frame(window, bg=PAPER)
        heading.pack(anchor="w", padx=28, pady=(12, 4))
        tk.Label(heading, text=title, bg=PAPER, fg=INK, font=(FONT, 15, "bold")).pack(side="left")
        tk.Label(heading, text=note, bg=PAPER, fg=MUTED, font=SMALL).pack(side="left", padx=(12, 0), pady=(4, 0))
        frame = tk.Frame(window, bg=CARD, highlightbackground=SAND, highlightthickness=2)
        frame.pack(fill="x", padx=28)
        return frame

    def label(frame, text, row, column):
        tk.Label(frame, text=text, bg=CARD, fg=INK, font=LABEL).grid(
            row=row, column=column, sticky="e", padx=(18, 8), pady=6)

    def choice(frame, values, current, row, column, width=11):
        box = ttk.Combobox(frame, values=values, state="readonly", width=width, font=TEXT)
        box.set(current)
        box.grid(row=row, column=column, sticky="w", pady=6, padx=(0, 18 if column == 3 else 0))
        return box

    trip = card("1　要搭哪一班", "站名可以只打一兩個字")
    label(trip, "出發站", 0, 0)
    start_box = StationBox(trip, settings["start_station"])
    start_box.grid(row=0, column=1, sticky="w", pady=6)
    label(trip, "抵達站", 0, 2)
    end_box = StationBox(trip, settings["end_station"])
    end_box.grid(row=0, column=3, sticky="w", pady=6, padx=(0, 18))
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
    id_box.grid(row=0, column=1, sticky="w", pady=6, padx=(0, 18), ipady=3)

    try_only = tk.BooleanVar(value=dry_run)

    # What the choices above come to.
    summary = tk.Label(window, bg=SAND, fg=INK, font=SMALL, justify="left", anchor="w", padx=14, pady=8)
    summary.pack(fill="x", padx=28, pady=(12, 0))

    def show_summary(*_):
        weekday = weekday_box.current()
        ride_day = ride_day_for(weekday)
        if try_only.get():
            what_happens = "只把訂票表單填好，不會送出。"
        elif id_box.get().strip():
            what_happens = "有填身分證字號：表單填好後會直接送出訂票。"
        else:
            what_happens = "沒填身分證字號：表單填好後，你自己輸入並按「訂票」。"
        summary.configure(text="乘車日：%s（%s），目前開賣的最後一個%s\n%s" % (
            ride_day.strftime("%Y/%m/%d"), WEEKDAYS[weekday], WEEKDAYS[weekday], what_happens))

    weekday_box.bind("<<ComboboxSelected>>", show_summary)
    id_box.bind("<KeyRelease>", show_summary)
    show_summary()

    tk.Checkbutton(window, text="只試填，不要真的送出訂票", variable=try_only, command=show_summary, bg=PAPER, fg=INK,
                   activebackground=PAPER, selectcolor=PAPER, font=LABEL).pack(anchor="w", padx=24, pady=(8, 0))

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
        }
        answer["id_number"] = typed_id
        answer["dry_run"] = try_only.get()
        window.destroy()

    buttons = tk.Frame(window, bg=PAPER)
    buttons.pack(anchor="e", padx=28, pady=(10, 16))
    tk.Button(buttons, text="取消", command=window.destroy, font=TEXT, bg=SAND, fg=INK, relief="flat",
              activebackground=SAND, padx=22, pady=6, cursor="hand2").pack(side="left", padx=(0, 12))
    tk.Button(buttons, text="開始", command=start, font=(FONT, 14, "bold"), bg=CLAY, fg=PAPER, relief="flat",
              activebackground=INK, activeforeground=PAPER, padx=34, pady=6, cursor="hand2").pack(side="left")
    window.bind("<Return>", lambda event: start())
    window.bind("<Escape>", lambda event: window.destroy())

    # Open in the middle of the screen, in front of the other windows.
    window.update_idletasks()
    window.geometry("+%d+%d" % ((window.winfo_screenwidth() - window.winfo_width()) // 2,
                                max(20, (window.winfo_screenheight() - window.winfo_height()) // 4)))
    window.lift()
    window.attributes("-topmost", True)
    window.after(300, lambda: window.attributes("-topmost", False))
    window.mainloop()
    return answer or None
