"""
東証上場銘柄一覧取得モジュール

JPX公式サイトから上場銘柄一覧（Excel）をダウンロードし、
業種別にフィルタリングする機能を提供する。
"""

import os
import time
import requests
import pandas as pd
from pathlib import Path

# JPX公式の上場銘柄一覧URL
JPX_STOCK_LIST_URL = "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xls"

CACHE_DIR = Path(__file__).parent.parent / ".cache"
CACHE_FILE = CACHE_DIR / "stock_list.xlsx"
CACHE_EXPIRY_SECONDS = 86400  # 24時間


def _is_cache_valid() -> bool:
    """キャッシュファイルが存在し、有効期限内かを確認"""
    if not CACHE_FILE.exists():
        return False
    file_age = time.time() - CACHE_FILE.stat().st_mtime
    return file_age < CACHE_EXPIRY_SECONDS


def download_stock_list() -> pd.DataFrame:
    """
    JPXから東証上場銘柄一覧をダウンロードし、DataFrameとして返す。
    キャッシュが有効な場合はキャッシュを使用する。
    """
    if _is_cache_valid():
        print("📋 キャッシュから銘柄一覧を読み込み中...")
        df = pd.read_excel(CACHE_FILE)
    else:
        print("📥 JPXから銘柄一覧をダウンロード中...")
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/120.0.0.0 Safari/537.36"
        }
        response = requests.get(JPX_STOCK_LIST_URL, headers=headers, timeout=30)
        response.raise_for_status()

        with open(CACHE_FILE, "wb") as f:
            f.write(response.content)

        df = pd.read_excel(CACHE_FILE)
        print(f"✅ {len(df)}銘柄をダウンロードしました")

    return df


def get_sectors() -> list[str]:
    """利用可能な業種（33業種）の一覧を返す"""
    df = download_stock_list()
    # JPXのExcelでは「33業種コード」「33業種区分」列がある
    sector_col = None
    for col in df.columns:
        if "33業種" in str(col) and "区分" in str(col):
            sector_col = col
            break
    if sector_col is None:
        # フォールバック: 列名のパターンマッチ
        for col in df.columns:
            if "業種" in str(col) and "コード" not in str(col):
                sector_col = col
                break

    if sector_col is None:
        raise ValueError("業種列が見つかりません。JPXのフォーマットが変更された可能性があります。")

    sectors = sorted(df[sector_col].dropna().unique().tolist())
    return sectors


def get_stocks_by_sector(sector: str) -> pd.DataFrame:
    """
    指定された業種の銘柄一覧を返す。

    Args:
        sector: 業種名（例：「情報・通信業」）

    Returns:
        pd.DataFrame: フィルタリングされた銘柄一覧
            columns: コード, 銘柄名, 業種, 市場区分
    """
    df = download_stock_list()

    # 列名の特定（JPXのExcel列: 日付, コード, 銘柄名, 市場・商品区分, 33業種コード, 33業種区分, ...）
    code_col = None
    name_col = None
    sector_col = None
    market_col = None

    for col in df.columns:
        col_str = str(col).strip()
        if col_str == "コード":
            code_col = col
        elif "銘柄名" in col_str or "会社名" in col_str:
            name_col = col
        elif col_str == "33業種区分":
            sector_col = col
        elif "市場" in col_str:
            market_col = col

    # フォールバック
    if sector_col is None:
        for col in df.columns:
            if "業種" in str(col) and "コード" not in str(col):
                sector_col = col
                break

    if code_col is None or name_col is None or sector_col is None:
        print(f"⚠️ 列名の検出に問題があります。検出された列: {df.columns.tolist()}")
        raise ValueError("必要な列が見つかりません")

    # 業種でフィルタリング
    filtered = df[df[sector_col] == sector].copy()

    if len(filtered) == 0:
        raise ValueError(
            f"業種「{sector}」に該当する銘柄が見つかりません。"
            f"\n利用可能な業種: {get_sectors()}"
        )

    # 結果のDataFrameを整形
    result = pd.DataFrame()
    result["コード"] = filtered[code_col].astype(str)
    result["銘柄名"] = filtered[name_col]
    result["業種"] = filtered[sector_col]
    if market_col:
        result["市場区分"] = filtered[market_col]
    else:
        result["市場区分"] = "不明"

    result = result.reset_index(drop=True)
    return result
