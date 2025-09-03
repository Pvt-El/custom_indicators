import numpy as np
import pandas as pd

'''
针对不同市场环境的调整
1. 牛市环境
M减小至40-45
N减小至21-25
低吸相关周期可适当缩短
目的：更快捕捉反弹机会，减少滞后
2. 震荡市
保持现有参数或略微增大
可增加过滤条件（如配合成交量）
目的：避免频繁假信号
3. 熊市环境
M增大至70-89
N增大至40-45
低吸阈值提高（更严格）
目的：减少抄底风险，等待更明确的反转信号
'''
# ----------- 超参数配置区 -----------

M = 55  
'''
M值调整高低点周期
减小（如35-40）：更敏感，适合短线和波动大的股票
增大（如70-89）：更稳定，适合中线和波动小的股票
'''
N = 34 
'''
N值调整（KDJ周期）
调整方向：
减小（如21-25）：信号更频繁，灵敏度增加
增大（如45-55）：过滤震荡，信号更可靠但更滞后
建议：KDJ周期建议与你的交易习惯匹配，一般短线可用21天
'''
SMA_N = 3  # VAR3计算的SMA窗口
'''
调整建议：将SMA_N从3增加到6-14之间，比如SMA_N = 10，使RSI信号更稳定。

'''

SMA_M = 1
EMA_FF = 3
EMA_MA15 = 21
EMA_VAR4 = 3   # VAR4的EMA窗口 
EMA_VAR8 = 3   # VAR8的EMA窗口
EMA_INST = 6
ROLLING_VAR7 = 90
DIP_BUY_THRESHOLD = 60  # 低吸阈值
'''
这些参数影响低吸信号的触发条件和强度，可以根据市场环境调整：
熊市：增加DIP_BUY_THRESHOLD至80-85，使低吸信号更严格
牛市：降低至60-65，更宽松地捕捉反弹机会
'''

DIP_BUY_MAX = 100      
VAR8_NORM = 618         # 低吸归一化因子

# 新增高位卖点超参数
TOP_SELL_THRESHOLD = 70    # 高位预警阈值
TOP_SELL_MAX = 100         # 高位预警最大值
'''
牛市环境：提高 top_sell_threshold 至 80-85
熊市环境：降低 top_sell_threshold 至 60-65
'''

def SMA(series, n=3, m=1):
    # 如果首行是NaN，用第一个非NaN值或0填充
    first_valid = series.dropna().iloc[0] if series.dropna().size > 0 else 0
    ret = [first_valid]
    for i in range(1, len(series)):
        prev = ret[-1]
        curr = (m * series.iloc[i] + (n - m) * prev) / n if not np.isnan(series.iloc[i]) else prev
        ret.append(curr)
    return pd.Series(ret, index=series.index)

def EMA(series, span):
    return series.ewm(span=span, adjust=False).mean()

def LLV(series, n):
    return series.rolling(window=n, min_periods=1).min()

def HHV(series, n):
    return series.rolling(window=n, min_periods=1).max()

def custom_indicators(df,
                      M=M, N=N,
                      sma_n=SMA_N, sma_m=SMA_M,
                      ema_ff=EMA_FF, ema_ma15=EMA_MA15,
                      ema_var4=EMA_VAR4, ema_var8=EMA_VAR8,
                      ema_inst=EMA_INST,
                      rolling_var7=ROLLING_VAR7,
                      dip_buy_threshold=DIP_BUY_THRESHOLD,
                      dip_buy_max=DIP_BUY_MAX,
                      var8_norm=VAR8_NORM):
    LC = df['close'].shift(1)
    RSI = SMA(np.maximum(df['close'] - LC, 0), sma_n, sma_m) / SMA(np.abs(df['close'] - LC), sma_n, sma_m) * 100
    FF = EMA(df['close'], ema_ff)
    MA15 = EMA(df['close'], ema_ma15)
    VAR1 = pd.Series(np.where((df.index.year >= 2038) & (df.index.month >= 1), 0, 1), index=df.index)
    VAR2 = df['low'].shift(1) * VAR1
    VAR3 = SMA(np.abs(df['low'] - VAR2), sma_n, sma_m) / SMA(np.maximum(df['low'] - VAR2, 0), sma_n, sma_m) * 100 * VAR1
    VAR4_raw = np.where(df['close'] * 1.3, VAR3 * 10, VAR3 / 10)
    VAR4 = EMA(pd.Series(VAR4_raw, index=df.index), ema_var4) * VAR1
    VAR5 = LLV(df['low'], M) * VAR1
    VAR6 = HHV(VAR4, M) * VAR1
    VAR7_raw = np.where(df['close'].rolling(window=rolling_var7).mean(), 1, 0)
    VAR7 = pd.Series(VAR7_raw, index=df.index) * VAR1
    VAR8_raw = np.where(df['low'] <= VAR5, (VAR4 + VAR6 * 2) / 2, 0)
    VAR8 = EMA(pd.Series(VAR8_raw, index=df.index), ema_var8) / var8_norm * VAR7 * VAR1
    
    dip_buy = pd.Series(np.where(VAR8 > dip_buy_threshold, dip_buy_max, VAR8), index=df.index) * VAR1
    retail_line = 100 * (HHV(df['high'], M) - df['close']) / (HHV(df['high'], M) - LLV(df['low'], M))
    RSV = (df['close'] - LLV(df['low'], N)) / (HHV(df['high'], N) - LLV(df['low'], N)) * 100
    K = SMA(RSV, sma_n, sma_m)
    D = SMA(K, sma_n, sma_m)
    J = 3 * K - 2 * D
    institution_line = EMA(J, ema_inst)
    
        # 计算高位预警卖点指标
    VAR5_high = HHV(df['high'], M) * VAR1   # 周期内最高价
    VAR8_high_raw = np.where(df['close'] >= VAR5_high * 0.95, (VAR4 + VAR6 * 2) / 2, 0)  # 接近高点
    VAR8_high = EMA(pd.Series(VAR8_high_raw, index=df.index), ema_var8) / var8_norm * VAR7 * VAR1
    # 反转 retail_line 为 top_line (高位指标)
    top_line = 100 - retail_line  # 反转零售线
    # RSI 高位超买
    rsi_high = np.where(RSI > 70, (RSI - 70) * 1.5, 0)  # RSI超过70视为高位
    # 综合评分
    top_sell_raw = (VAR8_high * 0.5 + rsi_high * 0.3 + (top_line/100) * 0.2) * 100
    top_sell = pd.Series(np.where(top_sell_raw > TOP_SELL_THRESHOLD, 
                                 TOP_SELL_MAX, top_sell_raw), index=df.index) * VAR1

    return pd.DataFrame({
        'RSI': RSI,
        'FF': FF,
        'MA15': MA15,
        'dip_buy': dip_buy,
        'retail_line': retail_line,
        'institution_line': institution_line,
        'top_sell': top_sell,
        'close': df['close'],
    }, index=df.index)