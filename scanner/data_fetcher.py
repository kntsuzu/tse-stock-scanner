"""
株価データ取得モジュール

yfinanceを使用して東証銘柄の株価データ（OHLCV）を並列取得する。
"""

import time
import yfinance as yf
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm


def fetch_single_stock(ticker_code: str, period: str = "3mo") -> dict | None:
    """
    単一銘柄の株価データを取得する。

    Args:
        ticker_code: 銘柄コード（4桁の数字）
        period: 取得期間（デフォルト: 3ヶ月）

    Returns:
        dict: {"code": str, "data": pd.DataFrame} or None
    """
    yf_ticker = f"{ticker_code}.T"

    for attempt in range(3):
        try:
            ticker = yf.Ticker(yf_ticker)
            hist = ticker.history(period=period)

            if hist.empty or len(hist) < 20:
                return None

            return {
                "code": ticker_code,
                "data": hist
            }
        except Exception:
            if attempt < 2:
                time.sleep(1 * (attempt + 1))
            continue

    return None


def fetch_stock_data(
    ticker_codes: list[str],
    period: str = "3mo",
    max_workers: int = 10,
    show_progress: bool = True
) -> dict[str, pd.DataFrame]:
    """
    複数銘柄の株価データを並列取得する。

    Args:
        ticker_codes: 銘柄コードのリスト
        period: 取得期間
        max_workers: 並列スレッド数
        show_progress: プログレスバーを表示するか

    Returns:
        dict: {銘柄コード: 株価DataFrame}
    """
    results = {}
    failed = []

    desc = "📊 株価データ取得中"
    progress = tqdm(total=len(ticker_codes), desc=desc, disable=not show_progress)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(fetch_single_stock, code, period): code
            for code in ticker_codes
        }

        for future in as_completed(futures):
            code = futures[future]
            try:
                result = future.result()
                if result is not None:
                    results[result["code"]] = result["data"]
                else:
                    failed.append(code)
            except Exception:
                failed.append(code)
            finally:
                progress.update(1)

    progress.close()

    success_count = len(results)
    fail_count = len(failed)
    total = len(ticker_codes)
    print(f"\n✅ データ取得完了: {success_count}/{total}銘柄成功"
          f"{'（' + str(fail_count) + '銘柄失敗）' if fail_count > 0 else ''}")

    return results
