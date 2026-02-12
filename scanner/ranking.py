"""
ランキング生成モジュール

全銘柄のスコアを集計し、買いシグナルランキングを生成する。
全業種クロスランキング機能を含む。
"""

import pandas as pd
from scanner.signals import calculate_buy_signal


def generate_ranking(
    stock_info: pd.DataFrame,
    stock_data: dict[str, pd.DataFrame],
    top_n: int = 20
) -> list[dict]:
    """
    全銘柄のテクニカルスコアを計算し、ランキングを生成する。
    """
    results = []

    for _, row in stock_info.iterrows():
        code = str(row["コード"])
        if code not in stock_data:
            continue

        df = stock_data[code]
        try:
            signal = calculate_buy_signal(df)
            results.append({
                "rank": 0,
                "code": code,
                "name": row["銘柄名"],
                "sector": row.get("業種", ""),
                "market": row.get("市場区分", ""),
                "price": signal["current_price"],
                "change_pct": signal["price_change_pct"],
                "total_score": signal["total_score"],
                # 個別スコア
                "gc_score": signal["golden_cross"]["score"],
                "gc_detail": "GC✨" if signal["golden_cross"]["golden_cross"] else "",
                "rsi_score": signal["rsi"]["score"],
                "rsi_value": signal["rsi"]["rsi"],
                "macd_score": signal["macd"]["score"],
                "macd_cross": "↑" if signal["macd"]["bullish_cross"] else "",
                "bb_score": signal["bollinger"]["score"],
                "bb_position": signal["bollinger"]["price_position"],
                "vol_score": signal["volume"]["score"],
                "vol_ratio": signal["volume"]["volume_ratio"],
                "stoch_score": signal["stochastic"]["score"],
                "stoch_k": signal["stochastic"]["k"],
                "stoch_cross": "↑" if signal["stochastic"]["bullish_cross"] else "",
                "ichimoku_score": signal["ichimoku"]["score"],
                "ichimoku_cloud": "雲抜" if signal["ichimoku"].get("cloud_breakout") else (
                    "雲上" if signal["ichimoku"].get("above_cloud") else ""),
                "adx_score": signal["adx"]["score"],
                "adx_value": signal["adx"]["adx"],
                "adx_trend": signal["adx"]["trend_strength"],
                "ma_dev_score": signal["ma_deviation"]["score"],
                "ma_dev_pct": signal["ma_deviation"]["deviation_pct"],
                "wr_score": signal["williams_r"]["score"],
                "wr_value": signal["williams_r"]["williams_r"],
                "signal_detail": signal
            })
        except Exception:
            continue

    results.sort(key=lambda x: x["total_score"], reverse=True)
    for i, item in enumerate(results):
        item["rank"] = i + 1

    return results[:top_n]


def format_ranking_table(ranking: list[dict], show_sector: bool = False) -> str:
    """
    ランキング結果をプレーンテキストのテーブル形式にフォーマットする。
    """
    if not ranking:
        return "⚠️ スコアが算出できた銘柄がありません。"

    lines = []
    lines.append("=" * 130)

    sector_col = "業種         | " if show_sector else ""
    header = (f"{'順位':>4} | {'コード':>6} | {'銘柄名':<16} | {sector_col}"
              f"{'株価':>10} | {'前日比':>7} | {'総合':>5} | "
              f"{'GC':>3} | {'RSI':>3} | {'MCD':>3} | {'BB':>3} | {'Vol':>3} | "
              f"{'Sto':>3} | {'一目':>3} | {'ADX':>3} | {'乖離':>3} | {'WR':>3} | シグナル")
    lines.append(header)
    lines.append("-" * 130)

    for item in ranking:
        signals = []
        if item["gc_detail"]:
            signals.append("GC✨")
        if item["rsi_value"] and item["rsi_value"] <= 30:
            signals.append(f"RSI{item['rsi_value']:.0f}")
        if item["macd_cross"]:
            signals.append("MACD↑")
        if item["vol_ratio"] and item["vol_ratio"] >= 1.5:
            signals.append(f"V{item['vol_ratio']:.1f}x")
        if item["stoch_cross"]:
            signals.append("Sto↑")
        if item["ichimoku_cloud"]:
            signals.append(item["ichimoku_cloud"])
        if item["wr_value"] is not None and item["wr_value"] <= -80:
            signals.append("WR↑")
        signal_str = " ".join(signals) if signals else "-"

        change_str = f"{item['change_pct']:+.2f}%"
        sector_str = f"{item['sector']:<10} | " if show_sector else ""

        lines.append(
            f"{item['rank']:>4} | {item['code']:>6} | {item['name']:<16} | {sector_str}"
            f"¥{item['price']:>9,.1f} | {change_str:>7} | "
            f"{item['total_score']:>5.1f} | "
            f"{item['gc_score']:>3.0f} | {item['rsi_score']:>3.0f} | "
            f"{item['macd_score']:>3.0f} | {item['bb_score']:>3.0f} | "
            f"{item['vol_score']:>3.0f} | {item['stoch_score']:>3.0f} | "
            f"{item['ichimoku_score']:>3.0f} | {item['adx_score']:>3.0f} | "
            f"{item['ma_dev_score']:>3.0f} | {item['wr_score']:>3.0f} | {signal_str}"
        )

    lines.append("=" * 130)
    lines.append("\n📖 スコア配分（100点満点）:")
    lines.append("   GC=ゴールデンクロス(12) | RSI=相対力指数(10) | MCD=MACD(10) | BB=ボリンジャー(10)")
    lines.append("   Vol=出来高急増(12) | Sto=ストキャスティクス(10) | 一目=一目均衡表(10)")
    lines.append("   ADX=トレンド強度(8) | 乖離=MA乖離率(8) | WR=Williams%R(10)")

    return "\n".join(lines)
