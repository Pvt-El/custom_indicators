import akshare as ak
import pandas as pd
from custom_indicators import custom_indicators
import sys
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import matplotlib
import os

matplotlib.use('Agg')
font_path = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
font_prop = FontProperties(fname=font_path)

def plot_indicators(result, buy_signals, symbol, stock_name, start_date, end_date, font_prop=font_prop):
    # 标记低吸信号
    buy_dates = buy_signals.index
    buy_prices = buy_signals['close']
    img_dir = os.path.join("output", symbol)
    os.makedirs(img_dir, exist_ok=True)

    plt.figure(figsize=(16, 8))
    price_min = min(result['close'].min(), result['MA15'].min())
    price_max = max(result['close'].max(), result['MA15'].max())
    margin = (price_max - price_min) * 0.05

    ax1 = plt.gca()
    ax2 = ax1.twinx()

    ax2.plot(result.index, result['close'], label='收盘价', color='blue', linewidth=2)
    ax2.plot(result.index, result['MA15'], label='MA15', color='brown', linestyle='--')
    ax2.set_ylim(price_min - margin, price_max + margin)
    ax2.set_ylabel("价格/信号", fontproperties=font_prop)

    ax1.plot(result.index, result['dip_buy'], label='dip_buy', color='orange', linewidth=1.5, linestyle='-')
    ax1.plot(result.index, result['top_sell'], label='top_sell', color='lightblue', linewidth=1, linestyle='--')

    ax1.bar(result.index, result['RSI'], label='RSI', color='green', alpha=0.5, width=1)
    ax1.bar(result.index, result['retail_line'], label='retail_line', color='gray', alpha=0.5, width=1)
    ax1.bar(result.index, result['institution_line'], label='institution_line', color='pink', alpha=0.53, width=1)
    ax1.set_ylim(0, 100)
    ax1.set_ylabel("指标(0-100)", fontproperties=font_prop)

    plt.title(f"{symbol} {stock_name} 各项指标与低吸信号", fontproperties=font_prop)
    plt.xlabel("日期", fontproperties=font_prop)
    ax2.legend(loc='upper right', prop=font_prop)
    ax1.legend(loc='upper left', prop=font_prop)
    plt.tight_layout()
    plt.savefig(os.path.join(img_dir, f"{symbol}_{start_date}_{end_date}_all.png"))

    # 子图展示
    # fig, axes = plt.subplots(4, 1, figsize=(16, 14), sharex=True)
    # axes[0].plot(result.index, result['close'], label='收盘价', color='blue', linewidth=2)
    # axes[0].plot(result.index, result['dip_buy'], label='dip_buy', color='orange', linewidth=2)
    # axes[0].plot(result.index, result['MA15'], label='MA15', color='brown', linestyle='--')
    # axes[0].scatter(buy_dates, buy_prices, color='red', label='低吸信号', marker='o', s=60)
    # axes[0].set_ylabel("价格/信号", fontproperties=font_prop)
    # axes[0].legend(loc='best', prop=font_prop)
    # axes[0].set_title(f"{symbol} {stock_name} 收盘价与低吸信号", fontproperties=font_prop)

    # axes[1].bar(result.index, result['RSI'], label='RSI', color='#228B22', alpha=0.7, width=1)
    # axes[1].set_ylabel("RSI", fontproperties=font_prop)
    # axes[1].legend(loc='best', prop=font_prop)
    # axes[1].set_title("RSI", fontproperties=font_prop)

    # axes[2].bar(result.index, result['retail_line'], label='retail_line', color='#696969', alpha=0.7, width=1)
    # axes[2].set_ylabel("retail_line", fontproperties=font_prop)
    # axes[2].legend(loc='best', prop=font_prop)
    # axes[2].set_title("retail_line", fontproperties=font_prop)

    # axes[3].bar(result.index, result['institution_line'], label='institution_line', color='#C71585', alpha=0.7, width=1)
    # axes[3].set_ylabel("institution_line", fontproperties=font_prop)
    # axes[3].legend(loc='best', prop=font_prop)
    # axes[3].set_title("institution_line", fontproperties=font_prop)

    # plt.xlabel("日期", fontproperties=font_prop)
    # plt.tight_layout()
    # fig.savefig(os.path.join(img_dir, f"{symbol}_{start_date}_{end_date}_subplots.png"))
    # # plt.show()  # 如需显示可取消注释
