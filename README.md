<p align="center">
  <img src="docs/hero.svg" alt="get_train_ticket" width="100%">
</p>

# get_train_ticket

用 Python 和 Selenium 自動打開台鐵「剩餘座位查詢」頁面，填好起訖站與時段，再按下「查詢」的小腳本。

> 這支腳本只做「查詢」。選車次、填身分證字號、送出訂票都不在程式裡。

## 它做了什麼

<p align="center">
  <img src="docs/flow.svg" alt="執行流程：開啟查詢頁、填抵達站、填出發站、選時段起點、人機驗證、按查詢" width="100%">
</p>

| 步驟 | 程式做的事 | 網頁欄位 |
| :-: | --- | --- |
| 1 | 開啟查詢頁 | — |
| 2 | 填抵達站 `0990-松山` | `endStation` |
| 3 | 填出發站 `1100` | `startStation` |
| 4 | 選時段起點 `00:00` | `startTime1` |
| 5 | 人機驗證，最長等 60 秒 | — |
| 6 | 按「查詢」一次 | `searchButton` |

查詢頁網址：

```text
https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime
```

## 架構

<p align="center">
  <img src="docs/architecture.svg" alt="架構：train_ticket.py 呼叫 Selenium，Selenium 透過 chromedriver 操作 Chrome，Chrome 連到台鐵網站" width="100%">
</p>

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
# Run the script
python3 train_ticket.py
```

## 目前寫在程式裡的查詢條件

| 項目 | 目前的值 | 程式裡的寫法 |
| --- | --- | --- |
| 抵達站 | `0990-松山` | `send_keys("0990-松山")` |
| 出發站 | `1100` | `send_keys("1100")` |
| 時段起點 | `00:00` | `select_by_value("00:00")` |
| 乘車日期 | 程式沒有設定 | — |

要換查詢條件，直接改 `train_ticket.py` 裡對應的那一行。

## 現況與已知限制

記錄日期：2026-11-30

- 已測過：用本機的假表單頁跑完整支腳本，站名和時段都有填進去，「查詢」按鈕被點了一次。這個測試沒有連到台鐵網站。
- 還沒測過：在現行的台鐵頁面上實際執行。
- 人機驗證那一段（流程圖的虛線框）是原始程式碼，沒有修改。2026-11-30 用非瀏覽器的方式抓取查詢頁時，頁面顯示的是圖片驗證碼輸入框，沒有看到勾選框；用瀏覽器打開時是否相同，還沒確認。
- `searchButton` 這個 id 沿用原始程式碼，還沒對照現行頁面。
- 程式結尾的 `driver.quit()` 目前是註解狀態。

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
