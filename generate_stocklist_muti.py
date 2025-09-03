import akshare as ak
import pandas as pd
from custom_indicators import custom_indicators
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from plot_indicators import plot_indicators
from matplotlib.font_manager import FontProperties
from plot_indicators import plot_indicators

# ----------- 超参数配置区 -----------
MAX_WORKERS = 8           # 线程数
TIMEOUT = 30              # 每只股票最大等待秒数
RECENT_DAYS = 5           # 筛选最近多少天
START_DATE = "2025-01-01"  # 数据筛选的起始日期
DIP_BUY_THRESHOLD = 10    # dip_buy信号阈值 80
CACHE_DIR = "indicators_cache"  # 指标缓存目录
OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True) 
# ----------- 股票分类参数 -----------
MAIN_PREFIX = ('000', '001', '002', '600', '601', '603')
CYB_PREFIX = ('300',)
KCB_PREFIX = ('688',)
ST_KEYWORD = 'ST'

# 获取全部A股列表
stock_list = ak.stock_info_a_code_name()

os.makedirs(CACHE_DIR, exist_ok=True)  # 确保目录存在
stock_list.to_pickle(os.path.join(CACHE_DIR, "stock_code_name.pkl"))

# 分类
main_board = stock_list[stock_list['code'].str.startswith(MAIN_PREFIX) & ~stock_list['name'].str.contains(ST_KEYWORD)]
cyb_board = stock_list[stock_list['code'].str.startswith(CYB_PREFIX) & ~stock_list['name'].str.contains(ST_KEYWORD)]
kcb_board = stock_list[stock_list['code'].str.startswith(KCB_PREFIX) & ~stock_list['name'].str.contains(ST_KEYWORD)]
st_board = stock_list[stock_list['name'].str.contains(ST_KEYWORD)]

def get_symbol(code):
    if code.startswith(MAIN_PREFIX):
        return f"sh{code}" if code.startswith(('600', '601', '603')) else f"sz{code}"
    elif code.startswith(CYB_PREFIX):
        return f"sz{code}"
    elif code.startswith(KCB_PREFIX):
        return f"sh{code}"
    else:
        return None

def dip_buy_worker(code, board_name):
    symbol = get_symbol(code)
    if symbol is None:
        return None
    try:
        df = ak.stock_zh_a_daily(symbol=symbol)
        if df is None or df.empty:
            print(f"{symbol} 的数据为空")
            return None
        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)
        df = df[df.index >= START_DATE]
        if df.empty or 'date' not in df.columns:
            return None
        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)
        df.rename(columns={'open':'open','close':'close','high':'high','low':'low','volume':'volume'}, inplace=True)
        indicators = custom_indicators(df)
        # 保存中间结果
        save_dir = f"{CACHE_DIR}/{board_name}"
        os.makedirs(save_dir, exist_ok=True)
        indicators.to_pickle(f"{save_dir}/{code}.pkl")
        # 低吸信号筛选
        recent = indicators.tail(RECENT_DAYS)

        if (recent['dip_buy'] > DIP_BUY_THRESHOLD).any():
            name = stock_list[stock_list['code']==code]['name'].values[0]
            start_date = indicators.index.min().strftime('%Y%m%d')
            end_date = indicators.index.max().strftime('%Y%m%d')
            buy_signals = indicators[indicators['dip_buy'] > DIP_BUY_THRESHOLD]
            # 生成图片
            print(name)
            plot_indicators(indicators, buy_signals, symbol, name, start_date, end_date)           
            return f"{code} {name}"
    except Exception as e:
        print(f"{board_name}: {code} 错误: {e}")
    return None

def find_dip_buy_multithread(stock_df, board_name, max_workers=MAX_WORKERS):
    result_stocks = []
    codes = list(stock_df['code'])
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(dip_buy_worker, code, board_name): code for code in codes}
        for future in tqdm(as_completed(futures), total=len(futures), desc=f"{board_name}进度"):
            code = futures[future]
            try:
                res = future.result(timeout=TIMEOUT)
                if res:
                    result_stocks.append(res)
            except Exception as e:
                print(f"{board_name}: {code} 超时或异常: {e}")
    return result_stocks



st_result = find_dip_buy_multithread(st_board, "ST板块")
with open(os.path.join(OUTPUT_DIR, "dip_buy_st.txt"), "w", encoding="utf-8") as f:
    for stock in st_result:
        f.write(stock + "\n")

kcb_result = find_dip_buy_multithread(kcb_board, "科创板")
with open(os.path.join(OUTPUT_DIR, "dip_buy_kcb.txt"), "w", encoding="utf-8") as f:
    for stock in kcb_result:
        f.write(stock + "\n")

cyb_result = find_dip_buy_multithread(cyb_board, "创业板")
with open(os.path.join(OUTPUT_DIR, "dip_buy_cyb.txt"), "w", encoding="utf-8") as f:
    for stock in cyb_result:
        f.write(stock + "\n")

main_result = find_dip_buy_multithread(main_board, "主板")
with open(os.path.join(OUTPUT_DIR, "dip_buy_main.txt"), "w", encoding="utf-8") as f:
    for stock in main_result:
        f.write(stock + "\n")

print("筛选完成，结果已保存到 dip_buy_main.txt、dip_buy_cyb.txt、dip_buy_kcb.txt、dip_buy_st.txt")