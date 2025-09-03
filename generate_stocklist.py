#已废弃

import akshare as ak
import pandas as pd
from custom_indicators import custom_indicators
from tqdm import tqdm

# 获取全部A股列表
stock_list = ak.stock_info_a_code_name()

# 分类
main_board = stock_list[stock_list['code'].str.startswith(('000', '001', '002', '600', '601', '603')) & ~stock_list['name'].str.contains('ST')]
cyb_board = stock_list[stock_list['code'].str.startswith('300') & ~stock_list['name'].str.contains('ST')]  # 创业板
kcb_board = stock_list[stock_list['code'].str.startswith('688') & ~stock_list['name'].str.contains('ST')]  # 科创板
st_board = stock_list[stock_list['name'].str.contains('ST')]  # ST股票

def get_symbol(code):
    if code.startswith(('600', '601', '603')):
        return f"sh{code}"
    elif code.startswith(('000', '001', '002', '300')):
        return f"sz{code}"
    elif code.startswith('688'):
        return f"sh{code}"
    else:
        return None

def find_dip_buy(stock_df, board_name):
    result_stocks = []
    for code in tqdm(stock_df['code'], desc=f"{board_name}进度"):
        symbol = get_symbol(code)
        if symbol is None:
            continue
        try:
            df = ak.stock_zh_a_daily(symbol=symbol)
            if df.empty or 'date' not in df.columns:
                continue
            df['date'] = pd.to_datetime(df['date'])
            df.set_index('date', inplace=True)
            df.rename(columns={'open':'open','close':'close','high':'high','low':'low','volume':'volume'}, inplace=True)
            indicators = custom_indicators(df)
            recent = indicators.tail(5)
            if (recent['dip_buy'] > 80).any():
                name = stock_list[stock_list['code']==code]['name'].values[0]
                result_stocks.append(f"{code} {name}")
                print(f"{board_name}: {code} 有低吸信号")
        except Exception as e:
            print(f"{board_name}: {code} 错误: {e}")
    return result_stocks

main_result = find_dip_buy(main_board, "主板")
cyb_result = find_dip_buy(cyb_board, "创业板")
kcb_result = find_dip_buy(kcb_board, "科创板")
st_result = find_dip_buy(st_board, "ST板块")

with open("dip_buy_main.txt", "w", encoding="utf-8") as f:
    for stock in main_result:
        f.write(stock + "\n")
with open("dip_buy_cyb.txt", "w", encoding="utf-8") as f:
    for stock in cyb_result:
        f.write(stock + "\n")
with open("dip_buy_kcb.txt", "w", encoding="utf-8") as f:
    for stock in kcb_result:
        f.write(stock + "\n")
with open("dip_buy_st.txt", "w", encoding="utf-8") as f:
    for stock in st_result:
        f.write(stock + "\n")

print("筛选完成，结果已保存到 dip_buy_main.txt、dip_buy_cyb.txt、dip_buy_kcb.txt")