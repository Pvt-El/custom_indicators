import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os 
import plotly.io as pio


def plot_indicators_plotly(result, buy_signals, symbol, stock_name, start_date, end_date):
    """
    使用Plotly绘制交互式指标图表
    """
    pio.renderers.default = "browser"
    # 创建具有两个y轴的子图
    fig = make_subplots(rows=2, cols=1, 
                        shared_xaxes=True, 
                        vertical_spacing=0.1,
                        row_heights=[0.7, 0.3],
                        specs=[[{"secondary_y": True}],
                               [{"secondary_y": False}]])
    
    # 添加K线图
    fig.add_trace(
        go.Scatter(
            x=result.index,
            y=result['close'],
            mode='lines',
            name='收盘价',
            line=dict(color='blue', width=2)
        ),
        row=1, col=1, secondary_y=True
    )
    
    # 添加MA15
    fig.add_trace(
        go.Scatter(
            x=result.index,
            y=result['MA15'],
            mode='lines',
            name='MA15',
            line=dict(color='brown', width=2, dash='dash'),
            visible='legendonly'  # 默认隐藏，可通过图例开关显示
        ),
        row=1, col=1, secondary_y=True
    )
    
    # 添加低吸信号
    if len(buy_signals) > 0:
        fig.add_trace(
            go.Scatter(
                x=buy_signals.index,
                y=buy_signals['close'],
                mode='markers',
                name='低吸信号',
                marker=dict(
                    color='red',
                    size=10,
                    symbol='circle',
                    line=dict(color='red', width=2)
                )
            ),
            row=1, col=1, secondary_y=True
        )
    
    # 添加dip_buy信号线
    fig.add_trace(
        go.Scatter(
            x=result.index,
            y=result['dip_buy'],
            mode='lines',
            name='dip_buy信号',
            line=dict(color='orange', width=2),
            visible='legendonly'  # 默认隐藏，可通过图例开关显示
        ),
        row=1, col=1, secondary_y=False
    )
    
    # 添加top_sell信号线
    fig.add_trace(
        go.Scatter(
            x=result.index,
            y=result['top_sell'],
            mode='lines',
            name='top_sell信号',
            line=dict(color='lightblue', width=2, dash='dash'),
            visible='legendonly'  # 默认隐藏，可通过图例开关显示
        ),
        row=1, col=1, secondary_y=False
    )
    
    # 添加RSI指标
    fig.add_trace(
        go.Bar(
            x=result.index,
            y=result['RSI'],
            name='RSI',
            marker_color='green',
            opacity=0.5
        ),
        row=2, col=1
    )
    
    # 添加retail_line指标
    fig.add_trace(
        go.Scatter(
            x=result.index,
            y=result['retail_line'],
            mode='lines',
            name='散户线',
            line=dict(color='gray', width=2),
            visible='legendonly'  # 默认隐藏，可通过图例开关显示
        ),
        row=2, col=1
    )
    
    # 添加institution_line指标
    fig.add_trace(
        go.Scatter(
            x=result.index,
            y=result['institution_line'],
            mode='lines',
            name='机构线',
            line=dict(color='pink', width=2),
            visible='legendonly'  # 默认隐藏，可通过图例开关显示
        ),
        row=2, col=1
    )
    
    # 更新布局
    fig.update_layout(
        title=f"{symbol} {stock_name} 各项指标与低吸信号",
        title_font_size=20,
        height=800,
        width=1200,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        ),
        hovermode="x unified",
        xaxis=dict(
            rangeslider=dict(visible=False),  # 关闭底部范围滑块
            type="date"
        ),
        yaxis=dict(title="指标(0-100)"),
        yaxis2=dict(title="价格"),
        yaxis3=dict(title="指标值", range=[0, 100])
    )
    
    # 设置y轴范围
    price_min = min(result['close'].min(), result['MA15'].min())
    price_max = max(result['close'].max(), result['MA15'].max())
    margin = (price_max - price_min) * 0.05
    fig.update_yaxes(range=[price_min - margin, price_max + margin], row=1, col=1, secondary_y=True)
    
    # 添加按钮来控制显示的指标
    buttons = [
        dict(
            label="全部指标",
            method="update",
            args=[{"visible": [True] * len(fig.data)}]
        ),
        dict(
            label="仅价格",
            method="update",
            args=[{"visible": [i == 0 or i == 2 for i in range(len(fig.data))]}]
        ),
        dict(
            label="仅RSI",
            method="update",
            args=[{"visible": [i in [0, 2, 5] for i in range(len(fig.data))]}]
        )
    ]
    
    fig.update_layout(
        updatemenus=[dict(
            type="dropdown",
            direction="down",
            x=0.1,
            y=1.15,
            buttons=buttons
        )]
    )
    
    # 保存为HTML文件（交互式）
    img_dir = os.path.join("output", symbol)
    os.makedirs(img_dir, exist_ok=True)
    html_path = os.path.join(img_dir, f"{symbol}_{start_date}_{end_date}_interactive.html")
    fig.write_html(html_path)
    
    # import webbrowser
    # webbrowser.open(f"file://{os.path.abspath(html_path)}")

    # 可选：保存为静态图片
    # png_path = os.path.join(img_dir, f"{symbol}_{start_date}_{end_date}_all.png")
    # fig.write_image(png_path)
    
    print(f"交互式图表已保存到: {html_path}")
    
    return fig