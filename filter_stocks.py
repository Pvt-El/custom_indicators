import os
import pandas as pd
import json
import time
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse
from threading import Lock
from ploty_indicators_ploty import plot_indicators_plotly

# 导入配置
from calculate_indicators import (
    INDICATORS_DIR, CACHE_DIR, OUTPUT_DIR, 
    get_symbol, MAX_WORKERS, TIMEOUT
)

# 默认配置
DEFAULT_RECENT_DAYS = 5  # 默认筛选最近5天
DEFAULT_CONDITIONS = {
    'dip_buy': {'value': 10, 'operator': '>'},  # dip_buy > 10
    'RSI': {'value': 30, 'operator': '<'}       # RSI < 30
}

def get_stock_name(code, stock_list):
    """获取股票名称"""
    if code in list(stock_list['code']):
        return stock_list[stock_list['code'] == code]['name'].values[0]
    return "未知"

def load_indicators_data(code):
    """加载单只股票的指标数据"""
    try:
        file_path = f"{INDICATORS_DIR}/{code[:3]}/{code}.pkl"
        if not os.path.exists(file_path):
            return None, f"指标文件不存在: {file_path}"
        
        indicators = pd.read_pickle(file_path)
        if indicators is None or indicators.empty:
            return None, "指标数据为空"
            
        return indicators, None
    except Exception as e:
        return None, f"加载指标出错: {str(e)}"

def check_condition(value, threshold_value, operator):
    """检查值是否满足条件"""
    if operator == '>':
        return value > threshold_value
    elif operator == '<':
        return value < threshold_value
    elif operator == '>=':
        return value >= threshold_value
    elif operator == '<=':
        return value <= threshold_value
    elif operator == '==':
        return value == threshold_value
    else:
        return False

def filter_stock_worker(code, recent_days, conditions, stock_list, visualize=False):
    """筛选单只股票的工作函数"""
    try:
        indicators, error = load_indicators_data(code)
        if indicators is None:
            return None, error
        
        # 获取最近N天的数据
        recent_data = indicators.tail(recent_days)
        if recent_data.empty:
            return None, "最近数据为空"
        
        # 检查是否满足所有条件
        meets_all_conditions = False
        
        # 检查是否在任意一天中满足所有条件
        for idx, row in recent_data.iterrows():
            meets_all_conditions_for_day = True
            
            for indicator, condition in conditions.items():
                if indicator not in row:
                    meets_all_conditions_for_day = False
                    break
                
                if not check_condition(
                    row[indicator], 
                    condition['value'], 
                    condition['operator']
                ):
                    meets_all_conditions_for_day = False
                    break
            
            if meets_all_conditions_for_day:
                meets_all_conditions = True
                break
        
        if not meets_all_conditions:
            return None, None
        
        # 满足条件，获取股票名称
        stock_name = get_stock_name(code, stock_list)
        result = {'code': code, 'name': stock_name}
        
        # 如果需要可视化
        if visualize:
            try:
                symbol = get_symbol(code)
            
                # 确定信号点 - 修改这部分代码
                signal_rows = []  # 用列表收集符合条件的行
                for idx, row in recent_data.iterrows():
                    meets_conditions = True
                    for indicator, condition in conditions.items():
                        if not check_condition(
                            row[indicator], 
                            condition['value'], 
                            condition['operator']
                        ):
                            meets_conditions = False
                            break
                
                    if meets_conditions:
                        signal_rows.append(row)
            
            # 一次性创建DataFrame
                buy_signals = pd.DataFrame(signal_rows) if signal_rows else pd.DataFrame()
            
            # 如果有信号点，生成图表
                if not buy_signals.empty:
                    start_date = indicators.index.min().strftime('%Y%m%d')
                    end_date = indicators.index.max().strftime('%Y%m%d')
                
                # 生成图表
                    plot_indicators_plotly(indicators, buy_signals, symbol, stock_name, start_date, end_date)
            except Exception as e:
                print(f"生成 {code} 可视化图表时出错: {e}")
        
        return result, None
    except Exception as e:
        return None, f"筛选错误: {str(e)}"

def filter_stocks(recent_days=DEFAULT_RECENT_DAYS, 
                conditions=DEFAULT_CONDITIONS, 
                visualize=False,
                max_workers=MAX_WORKERS,
                output_file=None):
    """
    筛选满足指定条件的股票
    
    参数:
    - recent_days: 检查最近几天的数据
    - conditions: 条件字典，格式为 {'指标名': {'value': 阈值, 'operator': '操作符'}}
                 操作符可以是 '>', '<', '>=', '<=', '=='
    - visualize: 是否为符合条件的股票生成可视化图表
    - max_workers: 最大线程数
    - output_file: 输出文件名，默认为基于当前时间生成
    
    返回:
    - 符合条件的股票列表，每项包含股票代码和名称
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # 读取股票列表
    if not os.path.exists(os.path.join(CACHE_DIR, "stock_code_name.pkl")):
        print("未找到股票列表文件，请先运行 fetch_stock_data.py")
        return []
    
    stock_list = pd.read_pickle(os.path.join(CACHE_DIR, "stock_code_name.pkl"))
    
    # 获取所有已计算指标的股票代码
    all_codes = []
    for root, dirs, files in os.walk(INDICATORS_DIR):
        for file in files:
            if file.endswith(".pkl"):
                code = file.split(".")[0]
                all_codes.append(code)
    
    if not all_codes:
        print("未找到任何已计算指标的股票数据")
        return []
    
    print(f"找到 {len(all_codes)} 只股票的指标数据，开始筛选...")
    
    # 生成筛选条件描述
    condition_desc = []
    for indicator, cond in conditions.items():
        condition_desc.append(f"{indicator} {cond['operator']} {cond['value']}")
    condition_text = " 且 ".join(condition_desc)
    
    print(f"筛选条件: 最近{recent_days}天内 {condition_text}")
    
    # 筛选符合条件的股票
    filtered_stocks = []
    lock = Lock()
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(
                filter_stock_worker, 
                code, 
                recent_days, 
                conditions, 
                stock_list,
                visualize
            ): code for code in all_codes
        }
        
        for future in tqdm(as_completed(futures), total=len(futures), desc="筛选进度"):
            try:
                result, error = future.result(timeout=TIMEOUT)
                if result:
                    with lock:
                        filtered_stocks.append(result)
                if error and "筛选错误" in error:
                    print(f"错误: {error}")
            except Exception as e:
                code = futures[future]
                print(f"{code} 筛选超时或异常: {e}")
    
    # 对结果按代码排序
    filtered_stocks.sort(key=lambda x: x['code'])
    
    # 确定输出文件名
    if not output_file:
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        condition_slug = "_".join([f"{k}{c['operator'].replace('>', 'gt').replace('<', 'lt')}{c['value']}" 
                                for k, c in conditions.items()])
        output_file = f"filtered_stocks_{recent_days}d_{condition_slug}_{timestamp}.json"
    
    output_path = os.path.join(OUTPUT_DIR, output_file)
    
    # 保存结果
    result_data = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "conditions": {
            "recent_days": recent_days,
            "indicators": conditions,
            "description": condition_text
        },
        "total_stocks": len(filtered_stocks),
        "stocks": filtered_stocks
    }
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result_data, f, indent=2, ensure_ascii=False)
    
    # 同时输出为文本格式，便于阅读
    txt_output_path = output_path.replace('.json', '.txt')
    with open(txt_output_path, 'w', encoding='utf-8') as f:
        f.write(f"筛选条件: 最近{recent_days}天内 {condition_text}\n")
        f.write(f"筛选时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"符合条件的股票数量: {len(filtered_stocks)}\n\n")
        f.write("代码\t名称\n")
        for stock in filtered_stocks:
            f.write(f"{stock['code']}\t{stock['name']}\n")
    
    print(f"筛选完成! 找到 {len(filtered_stocks)} 只符合条件的股票")
    print(f"结果已保存至: {output_path}")
    print(f"文本结果: {txt_output_path}")
    
    return filtered_stocks

def main():
    """主函数，解析命令行参数"""
    parser = argparse.ArgumentParser(description='筛选满足条件的股票')
    parser.add_argument('--days', type=int, default=DEFAULT_RECENT_DAYS, help=f'检查最近几天的数据，默认 {DEFAULT_RECENT_DAYS}')
    parser.add_argument('--workers', type=int, default=MAX_WORKERS, help=f'最大线程数，默认 {MAX_WORKERS}')
    parser.add_argument('--visualize', action='store_true', help='为符合条件的股票生成可视化图表')
    
    # 添加自定义条件参数
    parser.add_argument('--dip-buy', type=float, help='dip_buy 指标阈值, 例如 --dip-buy=10 表示 dip_buy > 10')
    parser.add_argument('--rsi', type=float, help='RSI 指标阈值, 例如 --rsi=30 表示 RSI < 30')
    parser.add_argument('--retail-line', type=float, help='散户线指标阈值')
    parser.add_argument('--top-sell', type=float, help='顶部抛售指标阈值')
    
    # 定义操作符参数
    parser.add_argument('--dip-buy-op', choices=['>', '<', '>=', '<=', '=='], default='>', help='dip_buy 操作符')
    parser.add_argument('--rsi-op', choices=['>', '<', '>=', '<=', '=='], default='<', help='RSI 操作符')
    parser.add_argument('--retail-line-op', choices=['>', '<', '>=', '<=', '=='], default='>', help='散户线操作符')
    parser.add_argument('--top-sell-op', choices=['>', '<', '>=', '<=', '=='], default='>', help='顶部抛售操作符')
    
    args = parser.parse_args()
    
    # 构建条件字典
    conditions = {}
    if args.dip_buy is not None:
        conditions['dip_buy'] = {'value': args.dip_buy, 'operator': args.dip_buy_op}
    if args.rsi is not None:
        conditions['RSI'] = {'value': args.rsi, 'operator': args.rsi_op}
    if args.retail_line is not None:
        conditions['retail_line'] = {'value': args.retail_line, 'operator': args.retail_line_op}
    if args.top_sell is not None:
        conditions['top_sell'] = {'value': args.top_sell, 'operator': args.top_sell_op}
    
    # 如果没有指定任何条件，使用默认条件
    if not conditions:
        conditions = DEFAULT_CONDITIONS
    
    filter_stocks(
        recent_days=args.days,
        conditions=conditions,
        visualize=args.visualize,
        max_workers=args.workers
    )

if __name__ == "__main__":
    main()