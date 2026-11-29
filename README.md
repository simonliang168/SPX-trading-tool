# 易經｜風控

用最近六根已收盤 SPX 日 K 起卦，判斷當日倉位鬆緊。吉凶不是買賣訊號，也不預測明天必升。

介面：香港繁體，iPhone 闊度日報。數據：Yahoo Finance `^GSPC`、`^VIX`。

## 規則

- 收盤高於開盤為陽，否則為陰（平盤為陰）。最舊一根是初爻。
- 吉卦八個：泰、大壯、夬、乾、大有、小畜、需、同人。
- 吉且收盤高於 MA20 → 風險**低** → 加倉＝滿倉。
- 其餘 → 風險**高** → 減倉＝一半，或觀望＝空倉。
- 照做：低選加倉；高選減倉或觀望。未滿 30 個照做日不下結論。

## 安裝

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 命令列

```bash
python3 -m iching_risk            # 今日日報
python3 -m iching_risk today
python3 -m iching_risk log --action 加倉
python3 -m iching_risk log --pnl -0.4
python3 -m iching_risk review
python3 -m iching_risk serve      # http://127.0.0.1:8000
```

網頁日誌按登入者分開存放。未登入時只記在瀏覽器，不會寫入共用檔。命令列日誌與網頁訪客分開。先前寫在倉庫 data 目錄的日誌不會自動搬到新位置，升級後由空白開始。

## 網頁

```bash
python3 -m iching_risk serve --port 8000
```

瀏覽器打開 http://127.0.0.1:8000 ，寬度按 iPhone（390px）。

## 測試

```bash
python3 -m pytest -q
```
