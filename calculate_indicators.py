import pandas as pd
import os
import sys
from custom_indicators import custom_indicators
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse
import json
import time
from ploty_indicators_ploty import plot_indicators_plotly

# ----------- 超参数配置区 -----------
MAX_WORKERS = 8           # 线程数
TIMEOUT = 30              # 每只股票最大等待秒数
DATA_DIR = "stock_data"   # 股票原始数据保存目录
INDICATORS_DIR = "indicators_data"  # 计算后的指标保存目录
CACHE_DIR = "indicators_cache"  # 分类缓存目录
START_DATE = "2022-01-01"  # 数据筛选的起始日期
FAILED_FILE = "logs/failed_indicators.json"  # 失败股票记录文件
DIP_BUY_THRESHOLD = 10    # 低吸信号阈值，用于筛选图表
OUTPUT_DIR = "output"     # 筛选结果和图表保存目录 (添加这一行)
def get_symbol(code):
    """
    根据股票代码返回带交易所前缀的symbol
    """
    if code.startswith(('0', '1', '2', '3')):
        return f"sz{code}"  # 深交所
    elif code.startswith(('5', '6', '7')) or code.startswith('68'):
        return f"sh{code}"  # 上交所
    elif code.startswith(('4', '8', '9')) and not code.startswith('68'):
        return f"bj{code}"  # 北交所
    else:
        return None

def calculate_indicators_for_stock(code, visualize=False, start_date=START_DATE):
    """
    计算单只股票的指标并可选生成可视化
    
    参数:
    - code: 股票代码，如"000001"
    - visualize: 是否生成可视化图表
    - start_date: 数据起始日期
    
    返回:
    - indicators: 计算好的指标DataFrame，如果失败则返回None
    - error: 错误信息，如果成功则为None
    """
    try:
        # 确定文件路径
        data_path = f"{DATA_DIR}/{code[:3]}/{code}.pkl"
        if not os.path.exists(data_path):
            return None, f"{code} 数据文件不存在"
        
        # 读取股票数据
        df = pd.read_pickle(data_path)
        if df is None or df.empty:
            return None, f"{code} 的数据为空"
        
        # 筛选日期
        df = df[df.index >= start_date]
        if df.empty:
            return None, f"{code} 在 {start_date} 之后无数据"
        
        # 计算指标
        indicators = custom_indicators(df)
        
        # 保存计算结果
        save_dir = f"{INDICATORS_DIR}/{code[:3]}"
        os.makedirs(save_dir, exist_ok=True)
        indicators.to_pickle(f"{save_dir}/{code}.pkl")
        
        # 可视化处理
        if visualize:
            try:
                # 读取股票名称
                stock_name = ""
                stock_list_path = os.path.join(CACHE_DIR, "stock_code_name.pkl")
                if os.path.exists(stock_list_path):
                    stock_list = pd.read_pickle(stock_list_path)
                    if code in list(stock_list['code']):
                        stock_name = stock_list[stock_list['code'] == code]['name'].values[0]
                
                # 获取股票代码前缀
                symbol = get_symbol(code)
                
                # 获取低吸信号
                buy_signals = indicators[indicators['dip_buy'] > DIP_BUY_THRESHOLD]
                
                # 生成可视化
                start_date_str = indicators.index.min().strftime('%Y%m%d')
                end_date_str = indicators.index.max().strftime('%Y%m%d')
                
                # 只有当有低吸信号时才生成图表
                if len(buy_signals) > 0:
                    plot_indicators_plotly(indicators, buy_signals, symbol, stock_name, start_date_str, end_date_str)
            except Exception as e:
                print(f"生成 {code} 可视化图表时出错: {e}")
        
        return indicators, None
    except Exception as e:
        return None, f"{code} 计算指标错误: {str(e)}"

def calculate_indicators_worker(code, save_dir=None, visualize=False, start_date=START_DATE):
    """计算单只股票指标的工作函数"""
    indicators, error = calculate_indicators_for_stock(code, visualize, start_date)
    if indicators is not None and save_dir is not None:
        # 保存计算结果
        os.makedirs(save_dir, exist_ok=True)
        indicators.to_pickle(f"{save_dir}/{code}.pkl")
    return code if indicators is not None else None, error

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
    
    print(f"已将 {len(failed_codes)} 个失败的指标计算记录保存到 {FAILED_FILE}")

def load_failed_stocks():
    """从文件中加载失败的股票代码"""
    if not os.path.exists(FAILED_FILE):
        return []
    
    try:
        with open(FAILED_FILE, 'r') as f:
            data = json.load(f)
        
        failed_codes = data.get("failed_codes", [])
        print(f"从 {FAILED_FILE} 加载了 {len(failed_codes)} 个失败的指标计算记录")
        return failed_codes
    except Exception as e:
        print(f"加载失败股票列表时出错: {e}")
        return []

def calculate_all_indicators(max_workers=MAX_WORKERS, start_date=START_DATE, 
                           visualize=False, force_all=False, single_stock=None):
    """
    计算股票指标并可选择性生成可视化
    
    参数:
    - max_workers: 最大线程数
    - start_date: 数据起始日期
    - visualize: 是否生成可视化图表
    - force_all: 是否强制计算所有股票
    - single_stock: 指定单只股票代码，如果为None则计算所有股票
    
    返回:
    - success_count: 成功计算的股票数量
    - error_count: 失败的股票数量
    """
    os.makedirs(INDICATORS_DIR, exist_ok=True)
    
    # 处理单只股票的情况
    if single_stock:
        print(f"开始计算单只股票 {single_stock} 的指标...")
        indicators, error = calculate_indicators_for_stock(
            single_stock, visualize=visualize, start_date=start_date
        )
        if indicators is not None:
            print(f"股票 {single_stock} 指标计算成功!")
            return 1, 0
        else:
            print(f"股票 {single_stock} 指标计算失败: {error}")
            return 0, 1
    
    # 读取股票列表
    if not os.path.exists(os.path.join(CACHE_DIR, "stock_code_name.pkl")):
        print(f"未找到股票列表文件，请先运行 fetch_stock_data.py")
        return 0, 0
    
    # 读取股票列表
    stock_list = pd.read_pickle(os.path.join(CACHE_DIR, "stock_code_name.pkl"))
    
    # 确定要计算指标的股票
    all_codes = list(stock_list['code'])
    
    if not force_all:
        # 检查是否有失败记录
        failed_codes = load_failed_stocks()
        
        if failed_codes:
            print(f"检测到之前有 {len(failed_codes)} 个股票指标计算失败")
            print("1. 仅计算之前失败的股票指标")
            print("2. 计算所有股票指标")
            
            while True:
                choice = input("请选择 [1/2]: ").strip()
                if choice in ["1", "2"]:
                    break
                print("无效选择，请重新输入")
            
            if choice == "1":
                print(f"将计算之前失败的 {len(failed_codes)} 只股票指标...")
                codes_to_calculate = failed_codes
            else:
                print(f"将计算所有 {len(all_codes)} 只股票指标...")
                codes_to_calculate = all_codes
        else:
            print(f"未检测到失败记录，将计算所有 {len(all_codes)} 只股票指标...")
            codes_to_calculate = all_codes
    else:
        print(f"已选择强制计算所有 {len(all_codes)} 只股票指标...")
        codes_to_calculate = all_codes
    
    # 计算指标
    success_count = 0
    error_count = 0
    failed_codes = []
    error_reasons = {}
    
    print(f"开始计算 {len(codes_to_calculate)} 只股票的指标...")
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(
                calculate_indicators_worker, 
                code, 
                f"{INDICATORS_DIR}/{code[:3]}", 
                visualize,
                start_date
            ): code for code in codes_to_calculate
        }
        
        for future in tqdm(as_completed(futures), total=len(futures), desc="计算进度"):
            code = futures[future]
            try:
                result, error = future.result(timeout=TIMEOUT)
                if result is not None:
                    success_count += 1
                else:
                    error_count += 1
                    failed_codes.append(code)
                    error_reasons[code] = error
                    if error:
                        print(f"错误: {error}")
            except Exception as e:
                error_count += 1
                failed_codes.append(code)
                error_reasons[code] = str(e)
                print(f"{code} 超时或异常: {e}")
    
    print(f"指标计算完成! 成功: {success_count}, 失败: {error_count}")
    
    # 保存失败记录
    if failed_codes:
        save_failed_stocks(failed_codes, error_reasons)
        print(f"您可以稍后运行程序重新计算这些失败的股票指标。")
    elif os.path.exists(FAILED_FILE):
        # 如果没有失败的股票且存在之前的失败记录，则删除
        os.remove(FAILED_FILE)
        print("所有股票指标计算成功，已清除之前的失败记录。")
    
    return success_count, error_count

def main():
    """主函数，解析命令行参数"""
    parser = argparse.ArgumentParser(description='计算股票技术指标')
    parser.add_argument('--force-all', action='store_true', help='强制计算所有股票指标，忽略失败记录')
    parser.add_argument('--workers', type=int, default=MAX_WORKERS, help=f'最大线程数，默认为 {MAX_WORKERS}')
    parser.add_argument('--start-date', type=str, default=START_DATE, help=f'起始日期，格式YYYY-MM-DD，默认 {START_DATE}')
    parser.add_argument('--stock', type=str, help='指定单只股票代码，如"000001"')
    parser.add_argument('--visualize', action='store_true', help='生成可视化图表')
    
    args = parser.parse_args()
    
    calculate_all_indicators(
        force_all=args.force_all, 
        max_workers=args.workers, 
        start_date=args.start_date,
        visualize=args.visualize,
        single_stock=args.stock
    )

if __name__ == "__main__":
    main()