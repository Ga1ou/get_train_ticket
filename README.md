![get_train_ticket 首圖](docs/banner.svg)

# get_train_ticket

> **English summary.** A small Windows tool for booking Taiwan Railway tickets. You pick the stations, the weekday, the time window and the train type in a settings window. The tool works out the latest ride date on sale, then either fills in the booking form in a Chrome window driven by Selenium, or opens the railway's quick booking page in your own browser next to a cheat sheet with copy buttons. You type the verification code yourself in both cases. Each release has a standalone exe built by GitHub Actions, and the unit tests run on every push. A phone page on GitHub Pages gives the same cheat sheet without installing anything.

在台鐵網站訂「最新開賣的週六早上、臺北到中壢的自強(3000)」的小工具。有兩種訂法，在設定視窗選：

| 訂法 | 程式做的事 | 你做的事 |
| --- | --- | --- |
| Chrome 自動填表 | 用 Selenium 開一個 Chrome，查座位、挑車次、填好訂票表單 | 輸入驗證碼 |
| [自己訂：瀏覽器加一張小抄](#自己訂瀏覽器加一張小抄) | 時間到了用你平常的瀏覽器打開訂票頁，旁邊放一張置頂的小抄 | 照小抄填表、輸入驗證碼、按「訂票」 |

> 兩種訂法，程式都不會辨識驗證碼圖片。頁面要求驗證碼時，由你本人輸入。

手機不能執行 exe。手機請用瀏覽器打開 **https://ga1ou.github.io/get_train_ticket/** ，不用安裝，見[手機版](#手機版打開網址就能用)。

## Chrome 自動填表做了什麼

![執行流程圖](docs/flow.svg)

| 步驟 | 程式做的事 | 說明 |
| :-: | --- | --- |
| 1 | 算出乘車日 | 已開賣的最後一個週六。週一執行時是 26 天後，例如 11/30 執行會查 12/26。 |
| 2 | 查剩餘座位 | 在「剩餘座位查詢」頁填日期、`1000-臺北`、`1100-中壢`、時段 `09:00` 到 `11:00`，按「查詢」。 |
| 3 | 驗證碼 | 頁面要求時等你本人輸入，打完按 Enter，最長等 180 秒。打完沒按 Enter，要等驗證碼 8 秒沒再改動，程式才替你按「查詢」。沒要求就跳過。 |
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

## 自己訂：瀏覽器加一張小抄

![自己訂：瀏覽器加一張小抄](docs/cheat-sheet.svg)

在設定視窗的「3 怎麼訂」選「開我平常用的瀏覽器，旁邊放一張小抄，我自己填」。這種訂法程式只做三件事：

| 步驟 | 程式做的事 |
| :-: | --- |
| 1 | 算出乘車日，和 Chrome 自動填表一樣是「開賣的最後一個週六」。 |
| 2 | 時間到了，把台鐵「個人訂票」的快速訂票頁交給你的預設瀏覽器打開，跟你自己點書籤一樣。可以選「現在」，也可以選幾點幾分。 |
| 3 | 顯示一張永遠在最上層的小抄：由上往下列出網頁上每一格要填什麼，站名、日期、身分證字號旁邊有「複製」按鈕。 |

程式不控制你的瀏覽器，也不讀網頁上的內容。填表、輸入驗證碼、按「訂票」都是你本人做。所以這種訂法不需要 Chrome 和 chromedriver，預設瀏覽器是 Edge 或 Firefox 也可以。

實際的樣子：

![訂票小抄](docs/cheat_sheet.png)

- 選了時間（例如 `00:00`）：按「開始」後小抄先出現並倒數，時間到才開網頁。等不及可以按「現在就開」。倒數中把小抄關掉，網頁就不會開。
- 乘車日是照「網頁打開的那一天」算的。週四晚上選 `00:00`，網頁在週五打開，乘車日就是週五才開賣的那個週六。
- 小抄上的身分證字號中間用 `*` 遮住，按「複製」拿到的是完整的字號。沒存身分證字號的話，那一格寫「自己輸入」。
- 快速訂票頁訂的是「時段裡第一班有位子的車」。想自己挑車次，在網頁上把「訂票方式」改成「依車次」。
- 這種訂法程式不知道你有沒有訂到，所以不會寫進 `logs/booked.txt`。

台鐵的規定：訂了票要在期限內付款或取消。自 2025-04-14 起，一個月內累積 6 次訂票未付款，會被停權 1 個月（已完成網路付款的不算）。這一條是 2026-12-03 從台鐵個人訂票頁抄下來的。

## 手機版：打開網址就能用

![手機版的三個畫面](docs/phone_page.png)

手機不能執行 exe，所以另外做了一個網頁，放在 GitHub Pages（GitHub 免費幫 repo 放網頁的功能）。用手機的瀏覽器打開就能用，不用安裝：

**https://ga1ou.github.io/get_train_ticket/**

它做的事和上面的「自己訂：瀏覽器加一張小抄」一樣，只是搬到手機上：

| 步驟 | 誰做 | 說明 |
| :-: | --- | --- |
| 1 | 你 | 選出發站、抵達站、星期幾、幾點訂、時段、車種、張數，按「下一步：看小抄」。站名可以打字找，打「台北」找得到「臺北」。 |
| 2 | 網頁 | 算出乘車日（規則和電腦版相同），顯示小抄：台鐵網頁上每一格要填什麼。站名和日期旁邊有「複製」。 |
| 3 | 你 | 按最下面的「打開台鐵訂票頁」，訂票頁會開在新的分頁。 |
| 4 | 你 | 照小抄填表，輸入身分證字號和驗證碼，自己按「訂票」。要再看小抄，切回原來那一頁。 |

「幾點訂」選了時間（例如 `00:00`）：小抄最上面會倒數，乘車日照那個時間點算。時間到了，網頁不會自己打開訂票頁，要你自己按按鈕。

和電腦版不一樣的地方：

| | 電腦版 exe | 手機版網頁 |
| --- | --- | --- |
| 安裝 | 下載 exe | 不用，打開網址 |
| 訂法 | Chrome 自動填表，或自己訂加小抄 | 只有自己訂加小抄 |
| 選了幾點訂 | 時間到自動打開訂票頁 | 只倒數，訂票頁要自己按 |
| 身分證字號 | 可以存在這台電腦，小抄上有「複製」 | 不存，在台鐵網頁上自己輸入 |
| 上次選的記在哪 | exe 旁邊的 `settings.ini` | 這支手機的瀏覽器裡 |

### 加到手機主畫面

加了之後手機桌面會多一個圖示，點下去就打開，不用再找網址。選單的名稱可能隨手機版本略有不同。

- iPhone（Safari）：按下方的分享鈕，選「加入主畫面」。
- Android（Chrome）：按右上角的「⋮」，選「加到主畫面」。

### 網頁不會把資料傳出去

- 網頁上沒有填身分證字號的地方。能打字的只有兩個找站名的格子。
- 為什麼不存身分證字號：`ga1ou.github.io` 底下的每個網頁共用同一塊瀏覽器儲存空間，存在這裡，同一個網址底下的其他網頁也讀得到。所以手機版不存。
- 網頁被設定成只能讀自己的檔案，自己不能對外傳送任何東西。這條規則寫在 `docs/index.html` 開頭（Content-Security-Policy），由瀏覽器負責擋。
- 上次選的車站、星期幾、幾點訂、時段、車種、張數記在手機瀏覽器裡，不會離開手機。清除瀏覽資料就沒了。
- 按鈕打開的是台鐵的網站，在那裡填的資料由台鐵處理。

### GitHub Pages 的設定（只要設一次）

在這個 repo 的 Settings → Pages：Source 選「Deploy from a branch」，Branch 選 `master`，按 Save。旁邊的資料夾選哪一個都可以：

| 資料夾選 | 網頁實際在哪 | 短網址 `…/get_train_ticket/` |
| --- | --- | --- |
| `/ (root)`（現在的設定） | `…/get_train_ticket/docs/` | 最上層的 `index.html` 會自動轉到 `docs/` |
| `/docs` | `…/get_train_ticket/` | 直接就是網頁 |

注意 Settings 有兩個：這裡說的是 repo 頁面最上面那排分頁的 Settings，不是右上角頭像裡的 Settings。

## 架構

![架構圖](docs/architecture.svg)

這張圖是 Chrome 自動填表的架構。「自己訂」不經過 Selenium：`train_ticket.py` 用 Python 內建的 `webbrowser` 把網址交給預設瀏覽器，再用 tkinter 畫小抄。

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

# Book by yourself: open the booking page in your own browser, with a cheat sheet
python train_ticket.py --own-browser

# Same, but wait until midnight before opening the page
python train_ticket.py --own-browser --open-at 00:00

# Let the script fill the pages in Chrome, whatever the settings window saved
python train_ticket.py --chrome
```

每次執行的紀錄會印在終端機，也會寫進 `logs/train_ticket.log`。身分證字號不會出現在紀錄裡。`logs/` 也不會被 commit。

## 不裝 Python：下載 exe（Windows）

![下載與使用](docs/download.svg)

給不想裝 Python 的人用。選 Chrome 自動填表時，電腦上要有 Google Chrome；選自己訂就不用。

1. 到這個 repo 的 [Releases](../../releases/latest) 頁面，下載 `get_train_ticket.exe`。
2. 放進一個自己的資料夾（例如桌面上的 `train`），不要直接在下載資料夾裡執行。
3. 要讓程式自己填身分證字號的話，等一下在視窗裡填就好。不填也可以，到時候自己在網頁上輸入。
4. 按兩下 `get_train_ticket.exe`。第一次執行 Windows 會跳出「Windows 已保護您的電腦」，按「其他資訊」→「仍要執行」。這是因為 exe 沒有付費的數位簽章。
5. 在跳出的視窗選車站、星期、時間和訂法，按「開始」。選 Chrome 自動填表，Chrome 會自己打開；選自己訂，會打開你平常的瀏覽器和一張小抄。

紀錄檔會寫在 exe 旁邊的 `logs` 資料夾。Chrome 自動填表跑完之後黑色視窗會停住，按 Enter 才關閉；自己訂的話，關掉小抄黑色視窗就跟著關。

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
| 車種 | 自強(3000)、太魯閣、普悠瑪、自強、莒光、復興，或不限車種。這六個和台鐵訂票頁的車種選項相同。 |
| 身分證字號 | 可以留空。Chrome 自動填表時，有填的話表單填好後程式會直接送出訂票；沒填就由你自己輸入並按「訂票」。自己訂的時候，有填的話小抄上會有「複製」按鈕。視窗下方會寫清楚這次會怎麼做。 |
| 怎麼訂 | 「程式開 Chrome 幫我填好，我只打驗證碼」，或「開我平常用的瀏覽器，旁邊放一張小抄，我自己填」。 |
| 幾點打開網頁 | 只有自己訂會用。「現在」，或每半小時一格的時間，例如 `00:00`。 |
| 只試填，不要真的送出訂票 | 勾了就只把訂票表單填好，不送出。自己訂的時候不能勾，因為程式本來就不會替你送出。 |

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
- 排程用的是 `settings.ini` 裡存的訂法。存的是「自己訂」時，排程到了只會打開你的瀏覽器和小抄，不會替你訂票。

## 預設的條件

都在 `train_ticket.py` 開頭：

| 項目 | 目前的值 | 程式裡的寫法 |
| --- | --- | --- |
| 出發站 | `1000-臺北` | `START_STATION = "1000-臺北"` |
| 抵達站 | `1100-中壢` | `END_STATION = "1100-中壢"` |
| 最早出發時間 | `09:00` | `WINDOW_START = "09:00"` |
| 出發時間要早於 | `11:00` | `WINDOW_END = "11:00"` |
| 車種 | 自強(3000) | `TRAIN_TYPE = "自強(3000)"`，可以選的六個列在 `TRAIN_TYPES` |
| 張數 | 1 | `TICKETS = 1` |
| 星期幾 | 週六 | `RIDE_WEEKDAY = 5` |
| 開賣天數 | 乘車日前 28 天；週五多開放隔週的週六、週日 | `BOOKING_DAYS_AHEAD = 28` |
| 訂法 | Chrome 自動填表 | `MODE = "chrome"`，自己訂是 `"own_browser"` |
| 幾點打開網頁（自己訂） | 馬上 | `OPEN_AT = ""`，等到半夜是 `"00:00"` |

站名要寫成「站碼-站名」，例如 `1000-臺北`。全部的站碼在 `stations.py`，是 2026-12-02 從台鐵「剩餘座位查詢」頁抄下來的。

有 `settings.ini` 時，以 `settings.ini` 的值為準（見上面「選路線的視窗」）。

改了上面的預設值或 `stations.py` 的站名之後，跑下面這一行，把它們抄一份給手機版網頁用（寫到 `docs/data.js`）。忘了跑，測試會失敗並提醒你。

```bash
# Copy the stations and the choices to the phone page
python tools/build_web.py
```

## 現況與已知限制

### 2026-12-31：手機版網頁

已確認的部分：

- 在這台電腦上用手機大小的畫面（寬 375、高 812）實際點過：打「台中」會找到「臺中」和「臺中港」；按「出發和抵達對調」；星期改成週日、幾點訂改成 `00:00`，乘車日從 2027/01/23 變成 2027/01/31；按「下一步」看小抄，小抄上面有倒數；按「複製」，按鈕變成「已複製」；按「上一步」回到選擇畫面，選的內容還在；在小抄畫面重新整理，小抄和倒數還在；出發站和抵達站選同一站，會被擋下來並說明原因。
- 自動測試用 Node 執行網頁的程式，和 `train_ticket.py` 比對：9 個時間點（含週五、跨年、2/29、23:59:30）乘上 7 個星期幾、4 種「幾點訂」，乘車日都相同；倒數的文字相同；5 組選擇下，小抄上要填的每一格都相同。
- 大按鈕連到的網址，和電腦版打開的是同一個。
- 網頁只讀了自己的檔案（網頁本身、樣式和三支程式），沒有連到別的地方，沒有錯誤訊息。
- 上面那張圖就是當時的畫面。
- GitHub Pages 開了之後，在正式網址用手機大小的畫面再點了一次：240 個車站都在；打「台中」找到「臺中」；幾點訂選 `00:00`，乘車日是 2027/01/30，小抄上有倒數；「複製」「上一步」正常，選的內容還在；大按鈕連到台鐵的訂票頁。網頁只讀了自己的檔案，沒有連到別的地方，沒有錯誤訊息。
- 短網址 `https://ga1ou.github.io/get_train_ticket/` 會自動轉到 `…/get_train_ticket/docs/` 的手機版網頁。

還沒跑過的部分：

- 沒有在真的手機上點過。複製之後到台鐵網頁長按貼上、訂票頁開在新的分頁、加到主畫面，都還沒試。
- 照手機版的小抄真的訂到一張票。
- 把 `1000-臺北` 貼進台鐵快速訂票頁的站名欄，電腦版也還沒試過（見下面 2026-12-03）。

已知限制：

- 手機版選了幾點訂，只會倒數。手機螢幕關掉或切到別的 App，倒數不會提醒你，要自己回來按按鈕。
- 手機版的內容跟著 `master` 走。推上去之後 GitHub 要一兩分鐘才換成新的，瀏覽器還會把舊的網頁留最多 10 分鐘。重新整理可以早一點看到。

### 2026-12-10：六個車種

車種選單從「自強(3000)、不限車種」變成台鐵訂票頁上的六個車種：自強(3000)、太魯閣、普悠瑪、自強、莒光、復興，加上不限車種。挑車次時要整個車種名稱相同，所以選「自強」不會挑到自強(3000)。

已確認的部分：

- 六個車種的名稱和順序，是 2026-12-10 從台鐵訂票頁（`tip121/query`）讀到的。
- 自動測試：每個車種只挑到自己的車次；選「自強」不會挑到自強(3000)；設定檔寫了六個以外的車種會被拒絕。

還沒跑過的部分：

- 太魯閣、普悠瑪、自強、莒光、復興這五個車種，還沒有在台鐵網站上實際查過。「剩餘座位查詢」結果列上的車種寫法如果和訂票頁的選項不同，這五個會挑不到車。

### 2026-12-03：自己訂、驗證碼等多久

2026-12-02 晚上的一次執行裡，四次查詢有兩次是程式太早按了「查詢」：驗證碼才打了 5 個字和 3 個字，停頓 2.5 秒，程式就當成打完了，台鐵回「驗證碼驗證失敗」。驗證碼是英數混合，看圖要比較久，所以改成等你按 Enter；8 秒沒再改動，程式才替你按。

已實際跑過的部分：

- `--own-browser --no-cheat-sheet`：台鐵快速訂票頁在預設瀏覽器打開，紀錄裡列出要填的八格。
- 小抄視窗，用假資料、不開瀏覽器：倒數到點時開網頁（晚了 0.14 秒）；倒數中關掉小抄，網頁不會開；按「現在就開」只開一次；「複製」拿到完整的身分證字號，站名拿到的是 `1000-臺北` 這種寫法。
- 設定視窗和小抄的畫面，就是這份說明裡的 `docs/window.png` 和 `docs/cheat_sheet.png`。
- 在自己的電腦用 PyInstaller 打包的 exe：`--help` 正常；`--no-window --own-browser --open-at` 開得出小抄視窗。

還沒跑過的部分：

- 照小抄在自己的瀏覽器真的訂到一張票。
- 把 `1000-臺北` 貼進快速訂票頁的站名欄。Chrome 自動填表是用打字填同一串字，貼上還沒試過。
- 車種選「不限車種」時，快速訂票頁的六個車種都不點，會不會被接受。
- 驗證碼改成「打完按 Enter，8 秒沒動才代按」之後，在台鐵網站上的實際表現。
- GitHub Actions 打包出來的 exe 的小抄。

### 2026-11-30：Chrome 自動填表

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

測試涵蓋不需要瀏覽器的部分：乘車日怎麼算、`settings.ini` 的讀寫與檢查、挑哪一班車、訂票紀錄、車站代碼表、驗證碼要停多久才替人按按鈕、幾點開網頁、小抄上列哪些欄位。
實際在台鐵網站上操作的部分沒有自動測試，改了之後要用 `--dry-run` 自己跑一次。

每次推到 `master` 或開 PR，GitHub Actions 會自動跑這些測試（`.github/workflows/tests.yml`）。

手機版網頁的測試在 `tests/test_web_page.py`：

- `docs/data.js`（網頁讀的車站和選項）和 `stations.py`、`train_ticket.py` 是同一份。忘了重新產生，測試會失敗並提醒你。
- 用 Node（執行 JavaScript 的程式）跑 `docs/booking.js`，和 `train_ticket.py` 比對：乘車日、倒數的文字、小抄上要填的每一格。電腦上沒裝 Node 時這幾個測試會跳過；在 GitHub Actions 上一定會跑。
- 網頁只載入自己的檔案、不能對外傳送、沒有填身分證字號的地方。
- 網頁和相關程式裡沒有身分證字號、手機號碼、Email。

## 檔案

```text
.
├── README.md
├── index.html               把短網址轉到 docs/ 裡的手機版網頁
├── .nojekyll                讓 GitHub Pages 照原樣放檔案
├── train_ticket.py
├── settings_window.py       選路線的視窗、訂票小抄
├── stations.py              車站代碼表
├── tools
│   └── build_web.py         把車站和選項抄給手機版網頁
├── tests
│   ├── test_train_ticket.py 自動測試
│   ├── test_web_page.py     手機版網頁的測試
│   └── web_values.js        讓測試用 Node 跑網頁的程式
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
    ├── cheat-sheet.svg
    ├── cheat_sheet.png
    ├── window.png
    ├── index.html          手機版網頁
    ├── app.css             手機版的樣式
    ├── app.js              手機版的畫面
    ├── booking.js          手機版的規則：乘車日、小抄
    ├── data.js             車站和選項（tools/build_web.py 產生）
    ├── app.webmanifest     加到主畫面時的名稱和圖示
    ├── icon.svg、icon-180.png、icon-192.png、icon-512.png
    ├── .nojekyll
    └── phone_page.png      手機版的三個畫面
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
