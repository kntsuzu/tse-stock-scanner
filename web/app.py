"""
東証銘柄スキャナー - Webダッシュボード

Flaskベースのシンプルなローカルサーバー。
業種別スキャン＆全業種クロスランキングに対応。
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, render_template, jsonify, request
from scanner.stock_list import get_sectors, get_stocks_by_sector
from scanner.data_fetcher import fetch_stock_data
from scanner.ranking import generate_ranking

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/sw.js")
def service_worker():
    """Service Workerはルートスコープから配信する必要がある"""
    return app.send_static_file("sw.js"), 200, {"Content-Type": "application/javascript"}


@app.route("/manifest.json")
def manifest():
    return app.send_static_file("manifest.json"), 200, {"Content-Type": "application/manifest+json"}


@app.route("/api/sectors")
def api_sectors():
    try:
        sectors = [s for s in get_sectors() if s != "-"]
        return jsonify({"success": True, "sectors": sectors})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


def _serialize_ranking(ranking: list[dict]) -> list[dict]:
    """ランキング結果をJSON用に整形"""
    result = []
    for item in ranking:
        result.append({
            "rank": item["rank"],
            "code": item["code"],
            "name": item["name"],
            "sector": item.get("sector", ""),
            "market": item.get("market", ""),
            "price": item["price"],
            "change_pct": item["change_pct"],
            "total_score": item["total_score"],
            "gc_score": item["gc_score"],
            "gc_detail": item["gc_detail"],
            "rsi_score": item["rsi_score"],
            "rsi_value": item["rsi_value"],
            "macd_score": item["macd_score"],
            "macd_cross": item["macd_cross"],
            "bb_score": item["bb_score"],
            "bb_position": item["bb_position"],
            "vol_score": item["vol_score"],
            "vol_ratio": item["vol_ratio"],
            "stoch_score": item["stoch_score"],
            "stoch_k": item["stoch_k"],
            "stoch_cross": item["stoch_cross"],
            "ichimoku_score": item["ichimoku_score"],
            "ichimoku_cloud": item["ichimoku_cloud"],
            "adx_score": item["adx_score"],
            "adx_value": item["adx_value"],
            "adx_trend": item["adx_trend"],
            "ma_dev_score": item["ma_dev_score"],
            "ma_dev_pct": item["ma_dev_pct"],
            "wr_score": item["wr_score"],
            "wr_value": item["wr_value"],
        })
    return result


@app.route("/api/scan")
def api_scan():
    sector = request.args.get("sector")
    top_n = request.args.get("top", 20, type=int)

    if not sector:
        return jsonify({"success": False, "error": "業種が指定されていません"}), 400

    try:
        stocks = get_stocks_by_sector(sector)
        total_stocks = len(stocks)
        ticker_codes = stocks["コード"].tolist()
        stock_data = fetch_stock_data(
            ticker_codes, period="3mo", max_workers=10, show_progress=False
        )
        ranking = generate_ranking(stocks, stock_data, top_n=top_n)

        return jsonify({
            "success": True,
            "mode": "sector",
            "sector": sector,
            "total_stocks": total_stocks,
            "analyzed_stocks": len(stock_data),
            "ranking": _serialize_ranking(ranking)
        })
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": f"スキャン中にエラー: {str(e)}"}), 500


@app.route("/api/scan-all")
def api_scan_all():
    """全業種クロスランキングAPI"""
    top_per_sector = request.args.get("top_per_sector", 5, type=int)
    final_top = request.args.get("top", 30, type=int)

    try:
        sectors = [s for s in get_sectors() if s != "-"]
        all_results = []
        total_analyzed = 0
        progress_sectors = []

        for sector in sectors:
            try:
                stocks = get_stocks_by_sector(sector)
                ticker_codes = stocks["コード"].tolist()
                stock_data = fetch_stock_data(
                    ticker_codes, period="3mo", max_workers=10, show_progress=False
                )
                total_analyzed += len(stock_data)

                if stock_data:
                    sector_ranking = generate_ranking(stocks, stock_data, top_n=top_per_sector)
                    for item in sector_ranking:
                        item["sector"] = sector
                    all_results.extend(sector_ranking)
                    progress_sectors.append({
                        "sector": sector,
                        "count": len(stocks),
                        "analyzed": len(stock_data),
                        "top_score": sector_ranking[0]["total_score"] if sector_ranking else 0
                    })
            except Exception:
                progress_sectors.append({"sector": sector, "count": 0, "analyzed": 0, "top_score": 0})

        # 全体ソート
        all_results.sort(key=lambda x: x["total_score"], reverse=True)
        for i, item in enumerate(all_results):
            item["rank"] = i + 1

        final_ranking = all_results[:final_top]

        return jsonify({
            "success": True,
            "mode": "all",
            "total_sectors": len(sectors),
            "total_analyzed": total_analyzed,
            "sector_progress": progress_sectors,
            "ranking": _serialize_ranking(final_ranking)
        })
    except Exception as e:
        return jsonify({"success": False, "error": f"全業種スキャン中にエラー: {str(e)}"}), 500


if __name__ == "__main__":
    print("🌐 東証銘柄スキャナー Webダッシュボード v2.0 起動中...")
    print("   http://localhost:5050 をブラウザで開いてください")
    app.run(debug=True, host="0.0.0.0", port=5050)
