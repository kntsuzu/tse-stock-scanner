#!/usr/bin/env python3
"""
東証銘柄スキャナー - メインスクリプト

使用例:
    python main.py --list-sectors              業種一覧を表示
    python main.py --sector "情報・通信業"       情報・通信業をスキャン
    python main.py --sector "銀行業" --top 10   銀行業の上位10件
    python main.py --all                        全業種クロスランキング
"""

import argparse
import sys
import time
from datetime import datetime

from scanner.stock_list import get_sectors, get_stocks_by_sector
from scanner.data_fetcher import fetch_stock_data
from scanner.ranking import generate_ranking, format_ranking_table


def print_banner():
    print()
    print("╔══════════════════════════════════════════════════════════════════╗")
    print("║       📈 東証銘柄スキャナー - 買いシグナルランキング v2.0        ║")
    print("║    TSE Stock Scanner - Buy Signal Ranking (10 Indicators)       ║")
    print("╚══════════════════════════════════════════════════════════════════╝")
    print()


def list_sectors():
    print("📋 利用可能な業種一覧（33業種分類）:")
    print("-" * 40)
    sectors = get_sectors()
    for i, sector in enumerate(sectors, 1):
        if sector == "-":
            continue
        print(f"  {i:2d}. {sector}")
    count = sum(1 for s in sectors if s != "-")
    print(f"\n合計: {count}業種")


def run_scan(sector: str, top_n: int):
    start_time = time.time()
    now = datetime.now().strftime("%Y年%m月%d日 %H:%M:%S")

    print(f"🔍 スキャン対象: {sector}")
    print(f"📅 実行日時: {now}")
    print(f"📊 表示件数: 上位{top_n}件")
    print()

    # Step 1
    print("━" * 60)
    print("Step 1/3: 銘柄一覧取得")
    print("━" * 60)
    stocks = get_stocks_by_sector(sector)
    print(f"🏢 {sector}の銘柄数: {len(stocks)}社")
    print()

    # Step 2
    print("━" * 60)
    print("Step 2/3: 株価データ取得（しばらくお待ちください...）")
    print("━" * 60)
    ticker_codes = stocks["コード"].tolist()
    stock_data = fetch_stock_data(ticker_codes, period="3mo", max_workers=10)
    print()

    # Step 3
    print("━" * 60)
    print("Step 3/3: テクニカル分析・ランキング生成（10指標）")
    print("━" * 60)
    print("🧮 テクニカル指標を計算中...")
    ranking = generate_ranking(stocks, stock_data, top_n=top_n)

    elapsed = time.time() - start_time
    print(f"⏱️ 処理時間: {elapsed:.1f}秒")
    print()

    print("🏆 買いシグナルランキング")
    print(f"   業種: {sector} | 分析銘柄数: {len(stock_data)} | 表示: 上位{top_n}件")
    print()
    print(format_ranking_table(ranking))
    print()

    _print_top_details(ranking)
    return ranking


def run_all_sectors_scan(top_per_sector: int = 5, final_top: int = 30):
    """全業種クロスランキング: 各業種TOP N → 全体でスコア順ソート"""
    start_time = time.time()
    now = datetime.now().strftime("%Y年%m月%d日 %H:%M:%S")

    print("🌐 全業種クロスランキング")
    print(f"📅 実行日時: {now}")
    print(f"📊 各業種上位{top_per_sector}件 → 全体上位{final_top}件")
    print()

    sectors = [s for s in get_sectors() if s != "-"]
    print(f"📋 対象業種数: {len(sectors)}業種")
    print()

    all_results = []
    total_analyzed = 0

    for i, sector in enumerate(sectors, 1):
        print(f"━━━ [{i}/{len(sectors)}] {sector} ━━━")
        try:
            stocks = get_stocks_by_sector(sector)
            print(f"  📥 {len(stocks)}銘柄のデータ取得中...")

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
                if sector_ranking:
                    print(f"  ✅ {len(stock_data)}銘柄分析完了 → "
                          f"TOP: {sector_ranking[0]['name']}({sector_ranking[0]['total_score']}点)")
                else:
                    print(f"  ⚠️ スコア算出可能な銘柄なし")
            else:
                print(f"  ⚠️ データ取得失敗")
        except Exception as e:
            print(f"  ❌ エラー: {e}")
        print()

    # 全業種の結果を統合してスコア順ソート
    all_results.sort(key=lambda x: x["total_score"], reverse=True)
    for i, item in enumerate(all_results):
        item["rank"] = i + 1

    final_ranking = all_results[:final_top]

    elapsed = time.time() - start_time
    print()
    print("=" * 70)
    print(f"🏆 全業種クロスランキング TOP{final_top}")
    print(f"   分析銘柄数: {total_analyzed} | 処理時間: {elapsed:.1f}秒")
    print("=" * 70)
    print()
    print(format_ranking_table(final_ranking, show_sector=True))
    print()

    _print_top_details(final_ranking, show_sector=True)
    return final_ranking


def _print_top_details(ranking: list[dict], show_sector: bool = False, count: int = 5):
    """上位銘柄の詳細分析を表示"""
    if not ranking:
        return

    print(f"\n📝 上位{min(count, len(ranking))}銘柄の詳細分析")
    print("=" * 60)
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]

    for item in ranking[:count]:
        sig = item["signal_detail"]
        medal = medals[item["rank"]-1] if item["rank"] <= len(medals) else f"#{item['rank']}"
        sector_str = f" [{item.get('sector', '')}]" if show_sector else ""

        print(f"\n{medal} {item['rank']}位: [{item['code']}] {item['name']}{sector_str}")
        print(f"   株価: ¥{item['price']:,.1f} ({item['change_pct']:+.2f}%)")
        print(f"   総合スコア: {item['total_score']}/100点")
        print(f"   ───────────────────────────────────────")
        print(f"   ゴールデンクロス:   {sig['golden_cross']['score']:>4}/12点"
              f"  {'✨GC発生!' if sig['golden_cross']['golden_cross'] else ''}")
        print(f"   RSI(14):           {sig['rsi']['score']:>4}/10点"
              f"  (RSI={sig['rsi']['rsi']})")
        print(f"   MACD:              {sig['macd']['score']:>4}/10点"
              f"  {'↗買いクロス!' if sig['macd']['bullish_cross'] else ''}")
        print(f"   ボリンジャー:      {sig['bollinger']['score']:>4}/10点"
              f"  ({sig['bollinger']['price_position']})")
        print(f"   出来高:            {sig['volume']['score']:>4}/12点"
              f"  (倍率: {sig['volume']['volume_ratio']}x)")
        print(f"   ストキャスティクス: {sig['stochastic']['score']:>4}/10点"
              f"  (%K={sig['stochastic']['k']})"
              f"  {'↗買いクロス!' if sig['stochastic']['bullish_cross'] else ''}")
        print(f"   一目均衡表:        {sig['ichimoku']['score']:>4}/10点"
              f"  {'🌤雲抜け!' if sig['ichimoku'].get('cloud_breakout') else ''}")
        print(f"   ADX:               {sig['adx']['score']:>4}/ 8点"
              f"  (ADX={sig['adx']['adx']}, {sig['adx']['trend_strength']})")
        print(f"   MA乖離率:          {sig['ma_deviation']['score']:>4}/ 8点"
              f"  ({sig['ma_deviation']['deviation_pct']}%)")
        print(f"   Williams %R:       {sig['williams_r']['score']:>4}/10点"
              f"  (WR={sig['williams_r']['williams_r']})")


def main():
    parser = argparse.ArgumentParser(
        description="東証銘柄スキャナー - 買いシグナルランキングシステム v2.0",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  python main.py --list-sectors                  業種一覧を表示
  python main.py --sector "情報・通信業"           情報・通信業をスキャン
  python main.py --sector "銀行業" --top 10       銀行業の上位10件
  python main.py --all                            全業種クロスランキング
  python main.py --all --top-per-sector 3 --top 50  各業種3件→全体50件
        """
    )
    parser.add_argument("--sector", "-s", type=str, help="スキャン対象の業種名")
    parser.add_argument("--top", "-t", type=int, default=20, help="表示する上位銘柄数（デフォルト: 20）")
    parser.add_argument("--list-sectors", "-l", action="store_true", help="利用可能な業種一覧を表示")
    parser.add_argument("--all", "-a", action="store_true", help="全業種クロスランキングを実行")
    parser.add_argument("--top-per-sector", type=int, default=5,
                        help="全業種ランキング時の業種あたり上位件数（デフォルト: 5）")

    args = parser.parse_args()
    print_banner()

    if args.list_sectors:
        list_sectors()
        return

    if args.all:
        try:
            run_all_sectors_scan(top_per_sector=args.top_per_sector, final_top=args.top)
        except KeyboardInterrupt:
            print("\n\n⏹️ スキャンを中断しました。")
            sys.exit(0)
        return

    if not args.sector:
        print("❌ エラー: --sector または --all オプションを指定してください。")
        print("   業種を確認: python main.py --list-sectors")
        print("   全業種ラン: python main.py --all")
        parser.print_help()
        sys.exit(1)

    try:
        run_scan(args.sector, args.top)
    except ValueError as e:
        print(f"❌ エラー: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\n⏹️ スキャンを中断しました。")
        sys.exit(0)


if __name__ == "__main__":
    main()
