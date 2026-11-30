![get_train_ticket 首圖](docs/hero.svg)

# get_train_ticket

用 Python 和 Selenium 自動打開台鐵「剩餘座位查詢」頁面，填好起訖站與時段起點，再按下「查詢」的小腳本。

> 這支腳本只做「查詢」。選車次、填身分證字號、送出訂票都不在程式裡。

## 它做了什麼

![執行流程圖](docs/flow.svg)

| 步驟 | 程式做的事 | 網頁欄位 |
| :-: | --- | --- |
| 1 | 開啟查詢頁 | — |
| 2 | 填抵達站 `1100-中壢` | `endStation` |
| 3 | 填出發站 `1000-臺北` | `startStation` |
| 4 | 選時段起點 `00:00` | `startTime1` |
| 5 | 頁面要求驗證碼時，等你本人在瀏覽器輸入，最長等 180 秒 | `verifyCode` |
| 6 | 按「查詢」一次 | `searchButton` |

按下「查詢」之後：

- 查詢被接受：把結果表格的前 10 班車印在終端機，瀏覽器視窗留著不關。
- 查詢沒被接受，或沒有人在時限內輸入驗證碼：從步驟 1 重來，最多 5 次。

腳本不會辨識驗證碼圖片。頁面沒有要求驗證碼時，步驟 5 直接跳過。

查詢頁網址：

```text
https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime
```

## 架構

![架構圖](docs/architecture.svg)

- `train_ticket.py`：你的腳本，決定要填什麼、按什麼。
- Selenium：Python 函式庫，把腳本的動作轉成 WebDriver 指令。
- chromedriver：瀏覽器驅動程式，收到指令後操作 Chrome。
- Chrome：實際打開網頁的瀏覽器。
- Selenium Manager：Selenium 內建的小工具，自動替你的 Chrome 版本挑對應的 chromedriver，所以程式裡不用寫 chromedriver 的路徑。

## 需求

- Python 3
- Selenium 4.6 以上
- Google Chrome

## 安裝與執行

```bash
# Install Selenium
pip install selenium
```

```bash
# Run the script (Linux / macOS)
python3 train_ticket.py
```

```powershell
# Run the script (Windows)
python train_ticket.py
```

Windows 上的 `python3` 可能指到 Microsoft Store 的空殼程式，執行後沒有任何輸出，所以用 `python`。

## 目前寫在程式裡的查詢條件

| 項目 | 目前的值 | 程式裡的寫法 |
| --- | --- | --- |
| 抵達站 | `1100-中壢` | `END_STATION = "1100-中壢"` |
| 出發站 | `1000-臺北` | `START_STATION = "1000-臺北"` |
| 時段起點 | `00:00` | `START_TIME = "00:00"` |
| 時段迄點 | 程式沒有設定 | — |
| 乘車日期 | 程式沒有設定 | — |

要換查詢條件，改 `train_ticket.py` 開頭對應的那一行。站名要寫成「站碼-站名」，例如 `1000-臺北`。

## 現況與已知限制

記錄日期：2026-11-30

- 已測過：在台鐵查詢頁實際執行，臺北到中壢、時段 00:00 到 08:00，查到 3 班車並印在終端機。那一次頁面沒有要求驗證碼。
- 還沒測過：由人輸入驗證碼之後自動按「查詢」的那一段。測試時頁面要求了驗證碼，但沒有人輸入，腳本等到時限後重來。
- 驗證碼：用 Selenium 開的 Chrome 有時會看到「因 v3 驗證未通過，請輸入驗證碼」和圖片驗證碼輸入框，有時不會。同一次執行裡，重新載入頁面後兩種情況都出現過。
- 頁面載入後大約第一秒內打的字不會留在欄位裡，所以腳本每填一個站名都會讀回來確認，沒填進去就重填。
- 時段：頁面說明一次最多查 8 小時。程式只把起點設成 `00:00`；選了之後頁面顯示的迄點是 `08:00`。
- 乘車日期：程式沒有設定；頁面的日期欄預設是當天。
- `startStation`、`endStation`、`startTime1`、`endTime1`、`verifyCode`、`searchButton` 這幾個 id 已對照 2026-11-30 的頁面。
- 腳本結束後瀏覽器視窗不會自動關閉，要自己關。

## 檔案

```text
.
├── README.md
├── train_ticket.py
└── docs
    ├── hero.svg
    ├── flow.svg
    └── architecture.svg
```
