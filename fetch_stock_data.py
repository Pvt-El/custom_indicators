import akshare as ak
import pandas as pd
import os
import sys
import json
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import random
import argparse

# ----------- 超参数配置区 -----------
MAX_WORKERS = 4           # 线程数
TIMEOUT = 30              # 每只股票最大等待秒数
DATA_DIR = "stock_data"   # 股票原始数据保存目录
CACHE_DIR = "indicators_cache"  # 指标缓存目录
FAILED_FILE = "logs/failed_stocks.json"  # 失败股票记录文件

# ----------- 股票分类参数 -----------
ST_KEYWORD = 'ST'  # 仅保留ST标识

def get_symbol(code):
    """
    根据股票代码返回带交易所前缀的symbol
    简化逻辑：只区分深市和沪市，不再区分板块
    深市：0、1、2、3开头
    沪市：5、6、7、8、9开头
    北交所：4、8开头(除了68开头的科创板)
    """
    if code.startswith(('0', '1', '2', '3')):
        return f"sz{code}"  # 深交所
    elif code.startswith(('5', '6', '7')) or code.startswith('68'):
        return f"sh{code}"  # 上交所
    elif code.startswith(('4', '8', '9')) and not code.startswith('68'):
        return f"bj{code}"  # 北交所
    else:
        return None

def fetch_stock_data_worker(code, max_retries=3, retry_delay=5):
    """获取单只股票数据的工作函数，添加重试机制"""
    symbol = get_symbol(code)
    if symbol is None:
        return None, f"无法确定 {code} 的交易所前缀"
    
    for attempt in range(max_retries):
        try:
            # 随机延迟，避免并发请求过多导致API限流
            time.sleep(random.uniform(0.1, 0.5))  
            
            df = ak.stock_zh_a_daily(symbol=symbol)
            if df is None or df.empty:
                return None, f"{symbol} 的数据为空"
            
            if 'date' not in df.columns:
                return None, f"{symbol} 数据中没有'date'列"
            
            # 标准化数据格式
            df['date'] = pd.to_datetime(df['date'])
            df.set_index('date', inplace=True)
            df.rename(columns={'open':'open','close':'close','high':'high','low':'low','volume':'volume'}, inplace=True)
            
            return df, None
        except Exception as e:
            if attempt < max_retries - 1:
                # 如果不是最后一次尝试，则等待后重试
                print(f"{symbol} 第{attempt+1}次尝试失败: {str(e)}，{retry_delay}秒后重试...")
                time.sleep(retry_delay)
            else:
                return None, f"{symbol} 错误(重试{max_retries}次后): {str(e)}"

def save_failed_stocks(failed_codes, reason_dict=None):
    """保存失败的股票代码到文件"""
    os.makedirs(os.path.dirname(FAILED_FILE), exist_ok=True)
    
    # 如果提供了错误原因字典，一起保存
    data = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "failed_codes": failed_codes
    }
    
    if reason_dict:
        data["reasons"] = reason_dict
    
    with open(FAILED_FILE, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"已将 {len(failed_codes)} 个失败的股票代码保存到 {FAILED_FILE}")

def load_failed_stocks():
    """从文件中加载失败的股票代码"""
    if not os.path.exists(FAILED_FILE):
        return []
    
    try:
        with open(FAILED_FILE, 'r') as f:
            data = json.load(f)
        
        failed_codes = data.get("failed_codes", [])
        print(f"从 {FAILED_FILE} 加载了 {len(failed_codes)} 个失败的股票代码")
        return failed_codes
    except Exception as e:
        print(f"加载失败股票列表时出错: {e}")
        return []

def fetch_all_stock_data(data_dir=DATA_DIR, max_workers=MAX_WORKERS, force_all=False):
    """
    获取股票数据并保存为PKL文件
    
    参数:
    - data_dir: 数据保存目录
    - max_workers: 最大线程数
    - force_all: 是否强制获取所有股票数据，忽略失败记录
    """
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(CACHE_DIR, exist_ok=True)
    
    # 获取股票列表
    print("获取A股股票列表...")
    stock_list = ak.stock_info_a_code_name()
    stock_list.to_pickle(os.path.join(CACHE_DIR, "stock_code_name.pkl"))
    
    # 只区分ST股票（如果需要）
    st_stocks = stock_list[stock_list['name'].str.contains(ST_KEYWORD)]
    non_st_stocks = stock_list[~stock_list['name'].str.contains(ST_KEYWORD)]
    
    # 保存ST和非ST股票信息
    st_stocks.to_pickle(os.path.join(CACHE_DIR, "st_stocks.pkl"))
    non_st_stocks.to_pickle(os.path.join(CACHE_DIR, "non_st_stocks.pkl"))
    
    # 确定要获取的股票
    all_codes = list(stock_list['code'])
    
    if not force_all:
        # 检查是否有失败记录
        failed_codes = load_failed_stocks()
        
        if failed_codes:
            print(f"检测到之前有 {len(failed_codes)} 个股票获取失败")
            print("1. 仅获取之前失败的股票数据")
            print("2. 获取所有股票数据")
            
            while True:
                choice = input("请选择 [1/2]: ").strip()
                if choice in ["1", "2"]:
                    break
                print("无效选择，请重新输入")
            
            if choice == "1":
                print(f"将获取之前失败的 {len(failed_codes)} 只股票数据...")
                codes_to_fetch = failed_codes
            else:
                print(f"将获取所有 {len(all_codes)} 只股票数据...")
                codes_to_fetch = all_codes
        else:
            print(f"未检测到失败记录，将获取所有 {len(all_codes)} 只股票数据...")
            codes_to_fetch = all_codes
    else:
        print(f"已选择强制获取所有 {len(all_codes)} 只股票数据...")
        codes_to_fetch = all_codes
    
    # 获取股票数据
    success_count = 0
    error_count = 0
    failed_codes = []
    error_reasons = {}
    
    print(f"开始获取 {len(codes_to_fetch)} 只股票的数据...")
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(fetch_stock_data_worker, code): code for code in codes_to_fetch}
        
        for future in tqdm(as_completed(futures), total=len(futures), desc="获取进度"):
            code = futures[future]
            try:
                df, error = future.result(timeout=TIMEOUT)
                if df is not None:
                    # 保存股票数据
                    os.makedirs(f"{data_dir}/{code[:3]}", exist_ok=True)
                    df.to_pickle(f"{data_dir}/{code[:3]}/{code}.pkl")
                    success_count += 1
                else:
                    print(f"错误: {error}")
                    error_count += 1
                    failed_codes.append(code)
                    error_reasons[code] = error
            except Exception as e:
                error_msg = f"{code} 超时或异常: {e}"
                print(error_msg)
                error_count += 1
                failed_codes.append(code)
                error_reasons[code] = str(e)
    
    print(f"数据获取完成! 成功: {success_count}, 失败: {error_count}")
    
    # 保存失败记录
    if failed_codes:
        save_failed_stocks(failed_codes, error_reasons)
        print(f"您可以稍后运行程序重新获取这些失败的股票数据。")
    elif os.path.exists(FAILED_FILE):
        # 如果没有失败的股票且存在之前的失败记录，则删除
        os.remove(FAILED_FILE)
        print("所有股票数据获取成功，已清除之前的失败记录。")
    
    return stock_list

def main():
    """主函数，解析命令行参数"""
    parser = argparse.ArgumentParser(description='获取股票数据')
    parser.add_argument('--force-all', action='store_true', help='强制获取所有股票数据，忽略失败记录')
    parser.add_argument('--workers', type=int, default=MAX_WORKERS, help=f'最大线程数，默认为 {MAX_WORKERS}')
    
    args = parser.parse_args()
    
    fetch_all_stock_data(force_all=args.force_all, max_workers=args.workers)

if __name__ == "__main__":
    main()

# python fetch_stock_data.py

# python fetch_stock_data.py
# 系统检测到失败记录，提示用户选择
# 选择1，仅获取之前失败的股票

#强制获取所有股票
#python fetch_stock_data.py --force-all

#使用更多线程
#python fetch_stock_data.py --workers 6