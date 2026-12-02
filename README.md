![get_train_ticket 首圖](docs/banner.svg)

# get_train_ticket

用 Python 和 Selenium 在台鐵網站找「最新開賣的週六早上、臺北到中壢的自強(3000)」，並開出那班車的訂票表單的小腳本。

> 腳本不會辨識驗證碼圖片。頁面要求驗證碼時，由你本人在 Chrome 視窗輸入。

## 它做了什麼

![執行流程圖](docs/flow.svg)

| 步驟 | 程式做的事 | 說明 |
| :-: | --- | --- |
| 1 | 算出乘車日 | 已開賣的最後一個週六。週一執行時是 26 天後，例如 11/30 執行會查 12/26。 |
| 2 | 查剩餘座位 | 在「剩餘座位查詢」頁填日期、`1000-臺北`、`1100-中壢`、時段 `09:00` 到 `11:00`，按「查詢」。 |
| 3 | 驗證碼 | 頁面要求時等你本人輸入，最長等 180 秒；沒要求就跳過。 |
| 4 | 挑車次 | 只看自強(3000)、出發時間在 09:00（含）到 11:00（不含）之間、有一般座的車次，取最早的一班。 |
| 5 | 開訂票表單 | 按那班車的「訂票」，讓表單上的車次、日期、起訖站、張數都正確（見下面「兩種訂票頁」）。沒有一般座就改開騰雲座艙的訂票表單。 |
| 6 | 送出訂票 | 見下面「身分證字號」。 |

查詢沒被接受，或沒有人在時限內輸入驗證碼時，從步驟 2 重來，最多 5 次。

### 兩種訂票頁

按「訂票」後台鐵會開出下面其中一種頁面，腳本兩種都認得：

| 訂票頁 | 什麼時候出現 | 腳本做的事 |
| --- | --- | --- |
| 一般的訂票頁 | 平常 | 頁面已經帶好車次、日期、起訖站，腳本逐項核對。 |
| 效能版訂票頁 | 台鐵公告的暫停服務時段，例如 2026-11-28 到 11-30 每晚 20:00 到隔日 00:20 | 頁面是空的，腳本自己選起訖站、日期、張數並填車次。 |

### 身分證字號

訂票表單需要身分證字號。腳本不把它寫在程式或 repo 裡，而是從下面兩個地方讀，先找到的算數：

1. 環境變數 `TRA_PID`
2. 檔案 `.env/id.txt` 的第一行（`.env/` 已列在 `.gitignore`，不會被 commit）

| 身分證字號 | 一般座訂票表單 | 騰雲座艙表單 |
| --- | --- | --- |
| 沒設定 | 你在 Chrome 視窗輸入身分證字號（和驗證碼），自己按「訂票」。腳本最長等 600 秒，再讀結果。 | 腳本填好其他欄位，你輸入身分證字號後按「查詢」，接下來自己操作。 |
| 有設定 | 腳本填身分證字號；頁面要求驗證碼時等你輸入，然後腳本按「訂票」。 | 腳本填好所有欄位，你按「查詢」，接下來自己操作。 |

設定方式：在設定視窗的「身分證字號」那一格填進去就好，程式會存到 `.env/id.txt`；把那一格清空再按「開始」就會刪掉。不用視窗的話，也可以自己在專案資料夾建立 `.env` 資料夾，裡面放一個 `id.txt`，內容只有身分證字號。

設定之後，只要頁面沒要求驗證碼，腳本就會自己訂到票，不會再問你。訂了票要在台鐵規定的期限內付款取票。

### 不會重複訂票

腳本每訂到一張票，就在 `logs/booked.txt` 記一行（乘車日、車次、訂票代碼、訂票時間）。再次執行時，如果這個乘車日已經有紀錄，腳本不開瀏覽器，直接結束。要同一天再訂一張，加 `--again`。

這份紀錄只知道這支腳本訂過的票。你在台鐵網站或 App 自己訂的、或取消掉的，它不知道。

## 架構

![架構圖](docs/architecture.svg)

- `train_ticket.py`：你的腳本，決定要填什麼、按什麼。
- Selenium：Python 函式庫，把腳本的動作轉成 WebDriver 指令。
- chromedriver：瀏覽器驅動程式，收到指令後操作 Chrome。
- Chrome：實際打開網頁的瀏覽器。
- Selenium Manager：Selenium 內建的小工具，自動替你的 Chrome 版本挑對應的 chromedriver，所以程式裡不用寫 chromedriver 的路徑。

## 需求

- Python 3
- Selenium 4.54 以上
- Google Chrome

## 安裝與執行

```bash
# Install Selenium
pip install -r requirements.txt
```

```powershell
# Find the train and open its booking form (Windows)
python train_ticket.py
```

```bash
# Same, on Linux / macOS
python3 train_ticket.py
```

Windows 上的 `python3` 可能指到 Microsoft Store 的空殼程式，執行後沒有任何輸出，所以用 `python`。

其他用法：

```powershell
# Only list the trains, open no booking form
python train_ticket.py --query-only

# Fill the booking form but do not send it
python train_ticket.py --dry-run

# Book even when this ride date is already on record
python train_ticket.py --again

# Use a ride date of your own instead of the latest Saturday
python train_ticket.py 2026/12/26

# Skip the regular seats and go straight to the business-class form
python train_ticket.py --business
```

每次執行的紀錄會印在終端機，也會寫進 `logs/train_ticket.log`。身分證字號不會出現在紀錄裡。`logs/` 也不會被 commit。

## 不裝 Python：下載 exe（Windows）

![下載與使用](docs/download.svg)

給不想裝 Python 的人用。電腦上仍然要有 Google Chrome。

1. 到這個 repo 的 [Releases](../../releases/latest) 頁面，下載 `get_train_ticket.exe`。
2. 放進一個自己的資料夾（例如桌面上的 `train`），不要直接在下載資料夾裡執行。
3. 要讓程式自己填身分證字號的話，等一下在視窗裡填就好。不填也可以，到時候自己在 Chrome 視窗輸入。
4. 按兩下 `get_train_ticket.exe`。第一次執行 Windows 會跳出「Windows 已保護您的電腦」，按「其他資訊」→「仍要執行」。這是因為 exe 沒有付費的數位簽章。
5. 在跳出的視窗選車站、星期、時間，按「開始」。Chrome 會自己打開。

紀錄檔會寫在 exe 旁邊的 `logs` 資料夾。跑完之後黑色視窗會停住，按 Enter 才關閉。

### 選路線的視窗

![選路線的視窗](docs/settings.svg)

exe 每次執行都會先開這個視窗，裡面是上次選的值。實際的樣子：

![設定視窗](docs/window.png)

| 欄位 | 可以選什麼 |
| --- | --- |
| 出發站、抵達站 | 台鐵訂票網站列出的 240 個車站。打一兩個字，清單會縮小；打「台北」也找得到「臺北」。 |
| 出發時間從、到 | 每半小時一格。挑的是出發時間在這段裡最早的一班，「到」那一刻不算。 |
| 星期幾搭車 | 週一到週日。乘車日是目前開賣的最後一個那一天，視窗下方會顯示日期。 |
| 張數 | 1 到 6 張。 |
| 車種 | 自強(3000)，或不限車種。 |
| 身分證字號 | 可以留空。有填的話，表單填好後程式會直接送出訂票；沒填就由你自己輸入並按「訂票」。視窗下方會寫清楚這次會怎麼做。 |
| 只試填，不要真的送出訂票 | 勾了就只把訂票表單填好，不送出。 |

- 按「開始」之後，選的值會存到 exe 旁邊的 `settings.ini`。這個檔案可以用記事本改，刪掉就回到預設值。
- 這個乘車日已經訂過的話，會先問你要不要再訂一張。
- 不想看到視窗（例如排程自動執行）：加 `--no-window`，直接用 `settings.ini` 的值。
- 用 `python train_ticket.py` 執行時預設不開視窗，加 `--setup` 才開；`settings.ini` 一樣會讀。

要加參數就從終端機執行：

```powershell
# Fill the booking form but do not send it
.\get_train_ticket.exe --dry-run
```

### 發布新版 exe

![發布流程](docs/release.svg)

exe 由 GitHub Actions 自動打包：推一個 `v` 開頭的 tag（例如 `v1.0.0`），`.github/workflows/build-exe.yml` 就會在 Windows 上用 PyInstaller 打包，並把 exe 掛到同名的 Release。

```bash
# Publish a new exe
git tag v1.0.0
git push origin v1.0.0
```

## 每週一自動執行（Windows）

```powershell
# Register a scheduled task: every Monday at 09:00
powershell -ExecutionPolicy Bypass -File register_weekly_task.ps1

# Pick another time
powershell -ExecutionPolicy Bypass -File register_weekly_task.ps1 -Time 21:00

# Remove the scheduled task
powershell -ExecutionPolicy Bypass -File register_weekly_task.ps1 -Remove
```

- 排程用登入中的使用者執行，Chrome 視窗會出現在桌面上。
- 排定的時間電腦沒開，下次開機登入後會補跑。週二到週四補跑，算出來的還是同一個週六。
- 頁面要求驗證碼、或沒設定身分證字號時，要有人在電腦前才訂得到票。
- 設了身分證字號之後，排程每週一都會真的訂一張票。哪一週不搭車，要自己取消訂位，或先把排程移除。

## 預設的條件

都在 `train_ticket.py` 開頭：

| 項目 | 目前的值 | 程式裡的寫法 |
| --- | --- | --- |
| 出發站 | `1000-臺北` | `START_STATION = "1000-臺北"` |
| 抵達站 | `1100-中壢` | `END_STATION = "1100-中壢"` |
| 最早出發時間 | `09:00` | `WINDOW_START = "09:00"` |
| 出發時間要早於 | `11:00` | `WINDOW_END = "11:00"` |
| 車種 | 自強(3000) | `TRAIN_TYPE = "自強(3000)"` |
| 張數 | 1 | `TICKETS = 1` |
| 星期幾 | 週六 | `RIDE_WEEKDAY = 5` |
| 開賣天數 | 乘車日前 28 天；週五多開放隔週的週六、週日 | `BOOKING_DAYS_AHEAD = 28` |

站名要寫成「站碼-站名」，例如 `1000-臺北`。全部的站碼在 `stations.py`，是 2026-12-02 從台鐵「剩餘座位查詢」頁抄下來的。

有 `settings.ini` 時，以 `settings.ini` 的值為準（見上面「選路線的視窗」）。

## 現況與已知限制

記錄日期：2026-11-30

已在台鐵網站實際跑過的部分：

- 算出乘車日 2026/12/26，查到 09:00 到 11:00 之間有兩班自強(3000)：193 次（09:39 開）和 117 次（10:20 開），一般座都有座位，騰雲座艙都顯示沒有座位。
- 一般的訂票頁：按 193 次的「訂票」，開出訂票表單，表單上的車次、日期、起訖站、張數都核對正確。沒有送出。
- 效能版訂票頁：22:00 在暫停服務時段實際訂到 193 次一張一般座。腳本設了 `TRA_PID`，自己填表、按「訂票」，並從完成頁讀到「訂票成功」、訂票代碼和付款期限。那一次訂票頁沒有要求驗證碼。
- 查詢頁的驗證碼：由人輸入並按 Enter 送出，腳本接著讀結果。
- 查詢頁的驗證碼打錯：頁面回「驗證碼驗證失敗」，腳本當成查詢沒被接受，從頭重來，不會誤判成沒有座位。
- 查詢被接受但沒有車次（查半夜的時段）：頁面回「查無資料」，腳本才當成沒有座位。
- 身分證字號從 `.env/id.txt` 讀出並填進訂票表單（用 `--dry-run`，沒有送出）。
- 同一個乘車日已有訂票紀錄時，腳本不開瀏覽器就結束。
- 用 `--business` 開騰雲座艙表單，起訖站、日期、時段都填進去了。

還沒跑過的部分：

- 在一般的訂票頁送出訂票。
- 訂票頁要求驗證碼的情況。
- 人輸入驗證碼後不按 Enter、由腳本代按按鈕的那一段。
- 沒設定身分證字號、由人輸入並按「訂票」之後，腳本讀結果的那一段。
- 騰雲座艙按「查詢」之後的頁面。腳本只填表單，後面的步驟沒有寫。
- 排程實際在週一被觸發的那一次。

其他已知的事：

- 驗證碼：用 Selenium 開的 Chrome 有時會看到「因 v3 驗證未通過，請輸入驗證碼」和圖片驗證碼輸入框，有時不會。同一次執行裡，重新載入頁面後兩種情況都出現過。
- 頁面載入後大約第一秒內打的字不會留在欄位裡，所以腳本每填一個欄位都會讀回來確認，沒填進去就重填。
- 日期欄會自己補斜線，所以腳本只打數字（`20261226`）。
- 「剩餘座位查詢」只列出全程有座位的車次，一般座賣完的車不會出現在一般座的清單裡。
- 騰雲座艙有沒有座位是看結果列的圖示（紅色叉號是沒有），不是看旁邊的文字。
- 腳本結束後瀏覽器視窗不會自動關閉，要自己關。
- 執行到一半把 Chrome 視窗關掉，腳本會停下來並在紀錄裡寫一行說明，不會再開新視窗。
- 送出訂票後如果看不出結果（既不是訂票完成頁，也不是退回的表單），腳本不會再送第二次，避免重複訂票。
- 設了身分證字號時，訂票表單被退回而頁面又沒有要求驗證碼，腳本就停下來，不會把同一張表單再送一次。

## 測試

```bash
# Run the tests (no browser needed)
python -m unittest discover -s tests -v
```

測試涵蓋不需要瀏覽器的部分：乘車日怎麼算、`settings.ini` 的讀寫與檢查、挑哪一班車、訂票紀錄、車站代碼表。
實際在台鐵網站上操作的部分沒有自動測試，改了之後要用 `--dry-run` 自己跑一次。

每次推到 `master` 或開 PR，GitHub Actions 會自動跑這些測試（`.github/workflows/tests.yml`）。

## 檔案

```text
.
├── README.md
├── train_ticket.py
├── settings_window.py       選路線的視窗
├── stations.py              車站代碼表
├── tests
│   └── test_train_ticket.py 自動測試
├── register_weekly_task.ps1
├── requirements.txt
├── requirements-build.txt   打包 exe 才需要的套件
├── LICENSE
├── SECURITY.md
├── .github
│   ├── dependabot.yml      有新版套件時自動開 PR
│   └── workflows
│       ├── build-exe.yml   打包 exe 的 GitHub Actions
│       └── tests.yml       自動測試
├── .gitignore
└── docs
    ├── banner.svg
    ├── flow.svg
    ├── architecture.svg
    ├── download.svg
    ├── release.svg
    ├── settings.svg
    └── window.png
```

只存在你的電腦上、不進 git 的檔案：

```text
.
├── .env
│   └── id.txt          身分證字號
├── settings.ini        視窗裡選的路線
└── logs
    ├── train_ticket.log  每次執行的紀錄
    └── booked.txt        訂過的票
```
