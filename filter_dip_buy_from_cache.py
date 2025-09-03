import os
import pandas as pd

def filter_dip_buy_from_cache(cache_dir, dip_buy_threshold=80, recent_days=5):
    result_stocks = []
    for fname in os.listdir(cache_dir):
        if fname.endswith('.pkl'):
            code = fname.replace('.pkl', '')
            try:
                indicators = pd.read_pickle(os.path.join(cache_dir, fname))
                recent = indicators.tail(recent_days)
                if (recent['dip_buy'] > dip_buy_threshold).any():
                    result_stocks.append(code)
            except Exception as e:
                print(f"{code} 读取或筛选异常: {e}")
    return result_stocks

# 示例：筛选主板
main_cache_dir = "indicators_cache/主板"
main_result = filter_dip_buy_from_cache(main_cache_dir)

with open("dip_buy_main_from_cache.txt", "w", encoding="utf-8") as f:
    for code in main_result:
        f.write(code + "\n")

print("缓存筛选完成，结果已保存到 dip_buy_main_from_cache.txt")