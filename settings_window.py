"""The settings window: a person picks the route here before the script starts.

train_ticket.py opens it when the script runs as an .exe, or with --setup.
"""
import tkinter as tk
from tkinter import messagebox, ttk

from stations import STATIONS

WEEKDAYS = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]  # index is date.weekday()
TIMES = ["%02d:%02d" % (hour, minute) for hour in range(24) for minute in (0, 30)] + ["23:59"]
TRAIN_TYPES = {"自強(3000)": "自強(3000)", "不限車種": ""}  # shown text -> start of the train name
MAX_TICKETS = 6  # the most tickets the railway sells in one booking

NAMES = [station.split("-", 1)[1] for station in STATIONS]
STATION_OF = dict(zip(NAMES, STATIONS))

PAPER, INK, MUTED, CLAY, SAND = "#F5F0E6", "#26231E", "#6B655A", "#C96442", "#EBE3D3"
FONT = "Microsoft JhengHei UI"


def same_name(text):
    """The railway writes 臺, most people type 台."""
    return text.strip().replace("台", "臺")


class StationBox(ttk.Combobox):
    """A station list that narrows down while the person types part of a name."""

    def __init__(self, parent, station):
        self.text = tk.StringVar(value=station.split("-", 1)[1])
        super().__init__(parent, textvariable=self.text, values=NAMES, height=12, width=12, font=(FONT, 12))
        self.bind("<KeyRelease>", self.narrow_down)

    def narrow_down(self, event):
        if event.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
            return
        typed = same_name(self.text.get())
        self["values"] = [name for name in NAMES if typed in name] or NAMES

    def station(self):
        """The chosen station as "code-name", or None when the text is not a station name."""
        return STATION_OF.get(same_name(self.text.get()))


def ask_settings(settings, ride_day_for, id_is_set, dry_run=False):
    """Show the window. Returns {"settings": ..., "dry_run": ...}, or None when the person cancels.

    settings: the values to start with, in the shape train_ticket.current_settings() returns.
    ride_day_for: a function from a weekday number to the date that would be booked.
    """
    answer = {}
    window = tk.Tk()
    window.title("台鐵訂票 get_train_ticket")
    window.configure(bg=PAPER)
    window.resizable(False, False)

    style = ttk.Style(window)
    style.configure("TCombobox", padding=4)
    window.option_add("*TCombobox*Listbox.font", (FONT, 12))

    tk.Label(window, text="要訂哪一班車？", bg=PAPER, fg=INK, font=(FONT, 20, "bold")).grid(
        row=0, column=0, columnspan=4, sticky="w", padx=28, pady=(24, 2))
    tk.Label(window, text="選好之後按「開始」，Chrome 會自己打開。設定會記住，下次不用重選。",
             bg=PAPER, fg=MUTED, font=(FONT, 10)).grid(row=1, column=0, columnspan=4, sticky="w", padx=28, pady=(0, 16))

    def label(text, row, column=0):
        tk.Label(window, text=text, bg=PAPER, fg=INK, font=(FONT, 12)).grid(
            row=row, column=column, sticky="e", padx=(28 if column == 0 else 12, 8), pady=7)

    def choice(values, current, row, column, width=10):
        box = ttk.Combobox(window, values=values, state="readonly", width=width, font=(FONT, 12))
        box.set(current)
        box.grid(row=row, column=column, sticky="w", pady=7, padx=(0, 28 if column == 3 else 0))
        return box

    label("出發站", 2)
    start_box = StationBox(window, settings["start_station"])
    start_box.grid(row=2, column=1, sticky="w", pady=7)
    label("抵達站", 2, 2)
    end_box = StationBox(window, settings["end_station"])
    end_box.grid(row=2, column=3, sticky="w", pady=7, padx=(0, 28))

    label("出發時間從", 3)
    from_box = choice(TIMES[:-1], settings["window_start"], 3, 1)
    label("到（不含）", 3, 2)
    until_box = choice(TIMES[1:], settings["window_end"], 3, 3)

    label("星期幾搭車", 4)
    weekday_box = choice(WEEKDAYS, WEEKDAYS[settings["ride_weekday"]], 4, 1)
    label("張數", 4, 2)
    tickets_box = choice([str(count) for count in range(1, MAX_TICKETS + 1)], str(settings["tickets"]), 4, 3)

    label("車種", 5)
    shown_type = next((shown for shown, start in TRAIN_TYPES.items() if start == settings["train_type"]),
                      "自強(3000)")
    type_box = choice(list(TRAIN_TYPES), shown_type, 5, 1)

    # What the choices above come to.
    summary = tk.Label(window, bg=SAND, fg=INK, font=(FONT, 11), justify="left", anchor="w", padx=14, pady=10)
    summary.grid(row=6, column=0, columnspan=4, sticky="we", padx=28, pady=(16, 6))

    def show_summary(*_):
        ride_day = ride_day_for(weekday_box.current())
        summary.configure(text="乘車日：%s（%s），目前開賣的最後一個%s\n身分證字號：%s" % (
            ride_day.strftime("%Y/%m/%d"), WEEKDAYS[weekday_box.current()], WEEKDAYS[weekday_box.current()],
            "已設定，程式會自己填" if id_is_set else "沒設定，到時候在 Chrome 視窗自己輸入"))

    weekday_box.bind("<<ComboboxSelected>>", show_summary)
    show_summary()

    try_only = tk.BooleanVar(value=dry_run)
    tk.Checkbutton(window, text="只試填，不要真的送出訂票", variable=try_only, bg=PAPER, fg=INK,
                   activebackground=PAPER, selectcolor=PAPER, font=(FONT, 11)).grid(
        row=7, column=0, columnspan=4, sticky="w", padx=24, pady=(4, 0))

    def start():
        start_station, end_station = start_box.station(), end_box.station()
        if not start_station or not end_station:
            messagebox.showwarning("站名不對", "請從清單選一個車站。\n可以只打一兩個字，清單會自動縮小。", parent=window)
            return
        if start_station == end_station:
            messagebox.showwarning("站名不對", "出發站和抵達站不能一樣。", parent=window)
            return
        if from_box.get() >= until_box.get():
            messagebox.showwarning("時間不對", "「出發時間從」要早於「到」。", parent=window)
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
        answer["dry_run"] = try_only.get()
        window.destroy()

    buttons = tk.Frame(window, bg=PAPER)
    buttons.grid(row=8, column=0, columnspan=4, sticky="e", padx=28, pady=(14, 24))
    tk.Button(buttons, text="取消", command=window.destroy, font=(FONT, 12), bg=SAND, fg=INK, relief="flat",
              activebackground=SAND, padx=18, pady=6, cursor="hand2").pack(side="left", padx=(0, 10))
    tk.Button(buttons, text="開始", command=start, font=(FONT, 12, "bold"), bg=CLAY, fg=PAPER, relief="flat",
              activebackground=INK, activeforeground=PAPER, padx=26, pady=6, cursor="hand2").pack(side="left")
    window.bind("<Return>", lambda event: start())
    window.bind("<Escape>", lambda event: window.destroy())

    # Open in the middle of the screen, in front of the other windows.
    window.update_idletasks()
    window.geometry("+%d+%d" % ((window.winfo_screenwidth() - window.winfo_width()) // 2,
                                (window.winfo_screenheight() - window.winfo_height()) // 3))
    window.lift()
    window.attributes("-topmost", True)
    window.after(300, lambda: window.attributes("-topmost", False))
    window.mainloop()
    return answer or None
