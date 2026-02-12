"""
テクニカル指標・買いシグナル計算モジュール

10のテクニカル指標を計算し、複合スコアで買いシグナルを評価する。

指標一覧（100点満点）:
  1. ゴールデンクロス (MA5/MA25)    - 12点
  2. RSI (14日)                     - 10点
  3. MACD                           - 10点
  4. ボリンジャーバンド (-2σ反発)     - 10点
  5. 出来高急増                      - 12点
  6. ストキャスティクス (%K/%D)       - 10点
  7. 一目均衡表 (雲抜け)             - 10点
  8. ADX (トレンド強度)              - 8点
  9. 移動平均乖離率 (25日)           - 8点
 10. Williams %R                    - 10点
"""

import numpy as np
import pandas as pd


# =============================================================
# 1. ゴールデンクロス（12点）
# =============================================================
def calc_moving_averages(df: pd.DataFrame) -> dict:
    close = df["Close"]
    ma5 = close.rolling(window=5).mean()
    ma25 = close.rolling(window=25).mean()

    if len(ma5.dropna()) < 2 or len(ma25.dropna()) < 2:
        return {"ma5": None, "ma25": None, "golden_cross": False, "score": 0}

    cur5, cur25 = ma5.iloc[-1], ma25.iloc[-1]
    prev5, prev25 = ma5.iloc[-2], ma25.iloc[-2]
    golden_cross = (prev5 <= prev25) and (cur5 > cur25)

    score = 0
    if golden_cross:
        score = 12
    elif cur5 > cur25:
        ratio = (cur5 - cur25) / cur25 * 100
        score = min(8, ratio * 3)
    elif (cur5 / cur25) > 0.98:
        score = 4

    return {
        "ma5": round(cur5, 1), "ma25": round(cur25, 1),
        "golden_cross": golden_cross, "score": round(score, 1)
    }


# =============================================================
# 2. RSI（10点）
# =============================================================
def calc_rsi(df: pd.DataFrame, period: int = 14) -> dict:
    close = df["Close"]
    delta = close.diff()
    if len(delta.dropna()) < period:
        return {"rsi": None, "oversold_bounce": False, "score": 0}

    gain = delta.where(delta > 0, 0)
    loss = (-delta).where(delta < 0, 0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))

    cur = rsi.iloc[-1]
    prev = rsi.iloc[-2] if len(rsi.dropna()) >= 2 else 50
    if np.isnan(cur):
        return {"rsi": None, "oversold_bounce": False, "score": 0}

    oversold_bounce = (prev <= 30) and (cur > prev)

    score = 0
    if oversold_bounce:
        score = 10
    elif cur <= 30:
        score = 8
    elif cur <= 40:
        score = 5
    elif 40 < cur <= 55:
        score = 2

    return {"rsi": round(cur, 1), "oversold_bounce": oversold_bounce, "score": round(score, 1)}


# =============================================================
# 3. MACD（10点）
# =============================================================
def calc_macd(df: pd.DataFrame) -> dict:
    close = df["Close"]
    if len(close) < 26:
        return {"macd": None, "signal": None, "histogram": None,
                "bullish_cross": False, "score": 0}

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    histogram = macd_line - signal_line

    cur_m, cur_s, cur_h = macd_line.iloc[-1], signal_line.iloc[-1], histogram.iloc[-1]
    prev_m, prev_s = macd_line.iloc[-2], signal_line.iloc[-2]
    bullish_cross = (prev_m <= prev_s) and (cur_m > cur_s)

    score = 0
    if bullish_cross:
        score = 10
    elif cur_m > cur_s:
        score = 7 if (cur_h > 0 and histogram.iloc[-2] < cur_h) else 4
    elif (cur_m - cur_s) / (abs(cur_s) + 0.001) > -0.05:
        score = 2

    return {
        "macd": round(cur_m, 2), "signal": round(cur_s, 2),
        "histogram": round(cur_h, 2), "bullish_cross": bullish_cross,
        "score": round(score, 1)
    }


# =============================================================
# 4. ボリンジャーバンド（10点）
# =============================================================
def calc_bollinger_bands(df: pd.DataFrame, period: int = 20) -> dict:
    close = df["Close"]
    if len(close) < period:
        return {"upper": None, "middle": None, "lower": None,
                "price_position": "不明", "bounce_from_lower": False, "score": 0}

    middle = close.rolling(window=period).mean()
    std = close.rolling(window=period).std()
    upper = middle + (std * 2)
    lower = middle - (std * 2)

    cur_price = close.iloc[-1]
    prev_price = close.iloc[-2]
    cur_lower, prev_lower = lower.iloc[-1], lower.iloc[-2]
    cur_upper, cur_mid = upper.iloc[-1], middle.iloc[-1]

    if cur_price <= cur_lower:
        position = "-2σ以下"
    elif cur_price <= cur_mid:
        position = "-2σ〜中央"
    elif cur_price <= cur_upper:
        position = "中央〜+2σ"
    else:
        position = "+2σ以上"

    bounce = (prev_price <= prev_lower) and (cur_price > cur_lower)

    score = 0
    if bounce:
        score = 10
    elif cur_price <= cur_lower:
        score = 7
    elif cur_price <= cur_lower * 1.02:
        score = 4
    elif position == "-2σ〜中央":
        score = 2

    return {
        "upper": round(cur_upper, 1), "middle": round(cur_mid, 1),
        "lower": round(cur_lower, 1), "price_position": position,
        "bounce_from_lower": bounce, "score": round(score, 1)
    }


# =============================================================
# 5. 出来高急増（12点）
# =============================================================
def calc_volume_surge(df: pd.DataFrame, avg_period: int = 20) -> dict:
    volume = df["Volume"]
    if len(volume) < avg_period:
        return {"current_volume": 0, "avg_volume": 0,
                "volume_ratio": 0, "is_surge": False, "score": 0}

    cur_vol = volume.iloc[-1]
    avg_vol = volume.iloc[-avg_period-1:-1].mean()
    if avg_vol == 0:
        return {"current_volume": int(cur_vol), "avg_volume": 0,
                "volume_ratio": 0, "is_surge": False, "score": 0}

    ratio = cur_vol / avg_vol
    is_surge = ratio >= 1.5
    price_up = df["Close"].iloc[-1] >= df["Close"].iloc[-2]

    score = 0
    if is_surge and price_up:
        if ratio >= 3.0:
            score = 12
        elif ratio >= 2.0:
            score = 10
        elif ratio >= 1.5:
            score = 7
    elif is_surge:
        score = 3
    elif ratio >= 1.2 and price_up:
        score = 2

    return {
        "current_volume": int(cur_vol), "avg_volume": round(avg_vol, 0),
        "volume_ratio": round(ratio, 2), "is_surge": is_surge,
        "score": round(score, 1)
    }


# =============================================================
# 6. ストキャスティクス（10点）
# =============================================================
def calc_stochastic(df: pd.DataFrame, k_period: int = 14, d_period: int = 3) -> dict:
    """
    %K = (現在値 - N日間最安値) / (N日間最高値 - N日間最安値) × 100
    %D = %Kの3日移動平均
    """
    if len(df) < k_period + d_period:
        return {"k": None, "d": None, "bullish_cross": False, "score": 0}

    low_min = df["Low"].rolling(window=k_period).min()
    high_max = df["High"].rolling(window=k_period).max()

    denom = high_max - low_min
    denom = denom.replace(0, np.nan)
    k = ((df["Close"] - low_min) / denom) * 100
    d = k.rolling(window=d_period).mean()

    cur_k, cur_d = k.iloc[-1], d.iloc[-1]
    prev_k, prev_d = k.iloc[-2], d.iloc[-2]

    if np.isnan(cur_k) or np.isnan(cur_d):
        return {"k": None, "d": None, "bullish_cross": False, "score": 0}

    # %Kが%Dを下から上抜け（買いシグナル）
    bullish_cross = (prev_k <= prev_d) and (cur_k > cur_d)

    score = 0
    if bullish_cross and cur_k < 30:
        score = 10  # 売られすぎ圏でのクロス
    elif bullish_cross and cur_k < 50:
        score = 7   # 中立圏でのクロス
    elif bullish_cross:
        score = 4
    elif cur_k < 20:
        score = 6   # 極度の売られすぎ
    elif cur_k < 30:
        score = 3

    return {
        "k": round(cur_k, 1), "d": round(cur_d, 1),
        "bullish_cross": bullish_cross, "score": round(score, 1)
    }


# =============================================================
# 7. 一目均衡表（10点）
# =============================================================
def calc_ichimoku(df: pd.DataFrame) -> dict:
    """
    転換線 = (9日高値 + 9日安値) / 2
    基準線 = (26日高値 + 26日安値) / 2
    先行スパンA = (転換線 + 基準線) / 2  ※26日先行
    先行スパンB = (52日高値 + 52日安値) / 2  ※26日先行
    """
    if len(df) < 52:
        return {"tenkan": None, "kijun": None, "above_cloud": False,
                "cloud_breakout": False, "score": 0}

    high = df["High"]
    low = df["Low"]
    close = df["Close"]

    tenkan = (high.rolling(9).max() + low.rolling(9).min()) / 2
    kijun = (high.rolling(26).max() + low.rolling(26).min()) / 2

    # 先行スパン（現在の値から計算、26日前のデータを使う）
    span_a = (tenkan + kijun) / 2
    span_b = (high.rolling(52).max() + low.rolling(52).min()) / 2

    cur_price = close.iloc[-1]
    prev_price = close.iloc[-2]
    cur_span_a = span_a.iloc[-1]
    cur_span_b = span_b.iloc[-1]
    prev_span_a = span_a.iloc[-2]
    prev_span_b = span_b.iloc[-2]
    cur_tenkan = tenkan.iloc[-1]
    cur_kijun = kijun.iloc[-1]

    cloud_top = max(cur_span_a, cur_span_b)
    cloud_bottom = min(cur_span_a, cur_span_b)
    prev_cloud_top = max(prev_span_a, prev_span_b)

    above_cloud = cur_price > cloud_top
    cloud_breakout = (prev_price <= prev_cloud_top) and (cur_price > cloud_top)
    tenkan_above_kijun = cur_tenkan > cur_kijun

    score = 0
    if cloud_breakout:
        score = 10  # 雲抜け（強い買いシグナル）
    elif above_cloud and tenkan_above_kijun:
        score = 7   # 雲の上 + 転換線 > 基準線
    elif above_cloud:
        score = 4   # 雲の上
    elif cur_price > cloud_bottom:
        score = 2   # 雲の中

    return {
        "tenkan": round(cur_tenkan, 1), "kijun": round(cur_kijun, 1),
        "above_cloud": above_cloud, "cloud_breakout": cloud_breakout,
        "score": round(score, 1)
    }


# =============================================================
# 8. ADX - トレンド強度（8点）
# =============================================================
def calc_adx(df: pd.DataFrame, period: int = 14) -> dict:
    """
    ADX > 25: トレンドあり
    +DI > -DI: 上昇トレンド
    """
    if len(df) < period * 2:
        return {"adx": None, "plus_di": None, "minus_di": None,
                "trend_strength": "不明", "score": 0}

    high = df["High"]
    low = df["Low"]
    close = df["Close"]

    # True Range
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    # +DM / -DM
    plus_dm = high.diff()
    minus_dm = -low.diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0)

    atr = tr.rolling(window=period).mean()
    plus_di = 100 * (plus_dm.rolling(window=period).mean() / atr)
    minus_di = 100 * (minus_dm.rolling(window=period).mean() / atr)

    dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di + 0.001)
    adx = dx.rolling(window=period).mean()

    cur_adx = adx.iloc[-1]
    cur_plus = plus_di.iloc[-1]
    cur_minus = minus_di.iloc[-1]

    if np.isnan(cur_adx):
        return {"adx": None, "plus_di": None, "minus_di": None,
                "trend_strength": "不明", "score": 0}

    if cur_adx >= 25:
        trend = "強トレンド" if cur_plus > cur_minus else "下降トレンド"
    else:
        trend = "レンジ"

    score = 0
    if cur_adx >= 25 and cur_plus > cur_minus:
        if cur_adx >= 40:
            score = 8   # 非常に強い上昇トレンド
        else:
            score = 5   # 上昇トレンド
    elif cur_adx < 20 and cur_plus > cur_minus:
        score = 2       # 弱いがDIはポジティブ

    return {
        "adx": round(cur_adx, 1), "plus_di": round(cur_plus, 1),
        "minus_di": round(cur_minus, 1), "trend_strength": trend,
        "score": round(score, 1)
    }


# =============================================================
# 9. 移動平均乖離率（8点）
# =============================================================
def calc_ma_deviation(df: pd.DataFrame, period: int = 25) -> dict:
    """
    乖離率 = (現在値 - MA) / MA × 100
    大きな負の乖離率 → 反発期待
    """
    close = df["Close"]
    if len(close) < period:
        return {"deviation_pct": None, "score": 0}

    ma = close.rolling(window=period).mean()
    cur_price = close.iloc[-1]
    cur_ma = ma.iloc[-1]

    if np.isnan(cur_ma) or cur_ma == 0:
        return {"deviation_pct": None, "score": 0}

    deviation = (cur_price - cur_ma) / cur_ma * 100

    # 前日の乖離率
    prev_price = close.iloc[-2]
    prev_ma = ma.iloc[-2]
    prev_dev = (prev_price - prev_ma) / prev_ma * 100 if prev_ma != 0 else 0

    score = 0
    if deviation <= -10:
        score = 8   # 大幅な売られすぎ→戻り期待
    elif deviation <= -5:
        score = 6
    elif deviation <= -3:
        score = 4
    elif -3 < deviation <= 0 and deviation > prev_dev:
        score = 2   # マイナス乖離から収束中

    return {
        "deviation_pct": round(deviation, 2),
        "score": round(score, 1)
    }


# =============================================================
# 10. Williams %R（10点）
# =============================================================
def calc_williams_r(df: pd.DataFrame, period: int = 14) -> dict:
    """
    %R = (N日間最高値 - 現在値) / (N日間最高値 - N日間最安値) × -100
    -80以下: 売られすぎ → 反発期待
    """
    if len(df) < period:
        return {"williams_r": None, "oversold": False, "score": 0}

    high_max = df["High"].rolling(window=period).max()
    low_min = df["Low"].rolling(window=period).min()
    denom = high_max - low_min

    wr = ((high_max - df["Close"]) / denom.replace(0, np.nan)) * -100

    cur = wr.iloc[-1]
    prev = wr.iloc[-2] if len(wr.dropna()) >= 2 else -50

    if np.isnan(cur):
        return {"williams_r": None, "oversold": False, "score": 0}

    oversold = cur <= -80
    bounce = (prev <= -80) and (cur > prev)

    score = 0
    if bounce:
        score = 10  # 売られすぎからの反発
    elif oversold:
        score = 7   # 売られすぎ圏
    elif cur <= -70:
        score = 3
    elif -60 <= cur <= -40:
        score = 1   # 中立

    return {
        "williams_r": round(cur, 1), "oversold": oversold,
        "score": round(score, 1)
    }


# =============================================================
# 統合スコア計算
# =============================================================
def calculate_buy_signal(df: pd.DataFrame) -> dict:
    """
    全10テクニカル指標を計算し、100点満点の複合スコアを返す。
    """
    gc = calc_moving_averages(df)
    rsi = calc_rsi(df)
    macd = calc_macd(df)
    bb = calc_bollinger_bands(df)
    vol = calc_volume_surge(df)
    stoch = calc_stochastic(df)
    ichimoku = calc_ichimoku(df)
    adx = calc_adx(df)
    ma_dev = calc_ma_deviation(df)
    wr = calc_williams_r(df)

    total_score = (
        gc["score"] + rsi["score"] + macd["score"] +
        bb["score"] + vol["score"] + stoch["score"] +
        ichimoku["score"] + adx["score"] + ma_dev["score"] + wr["score"]
    )

    current_price = df["Close"].iloc[-1]
    prev_price = df["Close"].iloc[-2] if len(df) >= 2 else current_price
    price_change_pct = ((current_price - prev_price) / prev_price) * 100

    return {
        "total_score": round(total_score, 1),
        "golden_cross": gc,
        "rsi": rsi,
        "macd": macd,
        "bollinger": bb,
        "volume": vol,
        "stochastic": stoch,
        "ichimoku": ichimoku,
        "adx": adx,
        "ma_deviation": ma_dev,
        "williams_r": wr,
        "current_price": round(current_price, 1),
        "price_change_pct": round(price_change_pct, 2)
    }
