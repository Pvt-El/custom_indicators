import akshare as ak
import pandas as pd
from custom_indicators import custom_indicators
import sys
from ploty_indicators_ploty import plot_indicators_plotly
# 获取个股数据（用 daily 替换 hist）
if len(sys.argv) < 2:
    print("请在命令行输入股票代码，例如：python3 test.py sz002600")
    sys.exit(1)

symbol = sys.argv[1]
print(f"当前分析股票代码：{symbol}")

df = ak.stock_zh_a_daily(symbol=symbol)

df['date'] = pd.to_datetime(df['date'])
df.set_index('date', inplace=True)
df = df[df.index >= '2025-01-01']


# 根据实际列名重命名
df.rename(columns={'open':'open','close':'close','high':'high','low':'low','volume':'volume'}, inplace=True)

# 计算指标
result = custom_indicators(df)
print(result.tail(20))

# 简单选股逻辑示例  
buy_signals = result[result['dip_buy'] > 10]
print("近一年低吸信号出现日期：")
print(buy_signals)

stock_info = pd.read_pickle("indicators_cache/stock_code_name.pkl")
stock_name = stock_info[stock_info['code'] == symbol[-6:]]['name'].values[0] if not stock_info[stock_info['code'] == symbol[-6:]].empty else symbol

start_date = result.index.min().strftime('%Y%m%d')
end_date = result.index.max().strftime('%Y%m%d')

fig = plot_indicators_plotly(result, buy_signals, symbol, stock_name, start_date, end_date)
#fig.show()
# plot_indicators(result, buy_signals, symbol, stock_name, start_date, end_date)
