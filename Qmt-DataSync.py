# -*- coding: utf-8 -*-
"""
QMT数据下载脚本
使用xtquant下载A股全量股票历史数据
保存到本地MySQL数据库，供后续策略分析使用

注意：运行此脚本需要安装QMT并配置好xtquant
"""
import pandas as pd
from xtquant import xtdata
import time
from db_config import get_connection, insert_stock_data, DB_CONFIG, TABLE_NAME


# 数据下载参数配置
DATA_START = '20240101'   # 数据开始日期（需要足够的历史数据计算MACD）
DATA_END = '20251231'     # 数据结束日期
SYNC_ALL_STOCKS = True    # 是否同步全量A股数据


def get_all_stock_codes():
    """
    获取A股全量股票代码列表
    """
    try:
        print("正在获取A股全量股票列表...")
        # 获取沪深京三市的所有股票
        stock_list = xtdata.get_stock_list_in_market(market=0)  # 0表示全市场
        print(f"获取到 {len(stock_list)} 只股票")
        return stock_list
    except Exception as e:
        print(f"获取股票列表失败：{e}")
        return []


def process_stock_data(stock_code):
    """
    处理单只股票的数据
    """
    try:
        res = xtdata.get_market_data(
            stock_list=[stock_code],
            period='1d',
            start_time=DATA_START,
            end_time='',
            count=-1,
            dividend_type='front',  # 前复权
            fill_data=True
        )
        
        if not res or 'close' not in res or stock_code not in res['close'].index:
            return None
        
        # 提取各字段数据
        close_df = res['close']
        open_df = res.get('open', None)
        high_df = res.get('high', None)
        low_df = res.get('low', None)
        volume_df = res.get('volume', None)
        
        # 获取日期列表
        dates = close_df.columns.tolist()
        
        # 构建数据DataFrame
        data_dict = {
            'date': dates,
            'close': close_df.loc[stock_code].values
        }
        
        if open_df is not None and stock_code in open_df.index:
            data_dict['open'] = open_df.loc[stock_code].values
        if high_df is not None and stock_code in high_df.index:
            data_dict['high'] = high_df.loc[stock_code].values
        if low_df is not None and stock_code in low_df.index:
            data_dict['low'] = low_df.loc[stock_code].values
        if volume_df is not None and stock_code in volume_df.index:
            data_dict['volume'] = volume_df.loc[stock_code].values
        
        df = pd.DataFrame(data_dict)
        
        # 转换日期格式
        df['date'] = pd.to_datetime(df['date'], format='%Y%m%d', errors='coerce')
        
        # 过滤掉无效数据
        df = df.dropna(subset=['date', 'close'])
        df = df.sort_values('date').reset_index(drop=True)
        
        return df
    except Exception as e:
        print(f"处理股票 {stock_code} 数据失败：{e}")
        return None


def download_all_stocks_data():
    """
    下载A股全量股票历史数据并保存到MySQL数据库
    """
    print("=" * 60)
    print("开始同步A股全量股票数据")
    print(f"日期范围：{DATA_START} 至 {DATA_END}")
    print("=" * 60)
    
    try:
        # 步骤1：下载全量数据
        print("\n步骤1：下载A股全量历史数据...")
        try:
            xtdata.download_history_data(
                stock_code='',  # 空表示全市场
                period='1d',
                start_time=DATA_START
            )
            print("下载完成，等待数据写入...")
            time.sleep(3)
        except Exception as e:
            print(f"下载数据时出现警告：{e}")
            print("继续尝试获取数据...")
        
        # 步骤2：获取股票列表
        print("\n步骤2：获取股票列表...")
        stock_list = get_all_stock_codes()
        if not stock_list:
            print("无法获取股票列表")
            return False
        
        # 步骤3：逐只股票处理数据
        print(f"\n步骤3：处理 {len(stock_list)} 只股票数据...")
        total_inserted = 0
        success_count = 0
        failed_count = 0
        
        for idx, stock_code in enumerate(stock_list, 1):
            try:
                print(f"[{idx}/{len(stock_list)}] 处理 {stock_code}...", end=' ')
                
                df = process_stock_data(stock_code)
                if df is not None and not df.empty:
                    affected_rows = insert_stock_data(df, stock_code)
                    total_inserted += affected_rows
                    success_count += 1
                    print(f"✓ ({len(df)} 条数据，新增 {affected_rows} 条)")
                else:
                    print("✗ (无数据)")
                    failed_count += 1
                
                # 每处理50只股票暂停一下，避免过度占用资源
                if idx % 50 == 0:
                    time.sleep(1)
                    
            except Exception as e:
                print(f"✗ (错误: {str(e)[:30]})")
                failed_count += 1
                continue
        
        # 步骤4：显示统计信息
        print("\n" + "=" * 60)
        print("数据同步完成!")
        print(f"处理股票数：{len(stock_list)}")
        print(f"成功：{success_count}，失败：{failed_count}")
        print(f"总新增数据条数：{total_inserted}")
        print(f"数据已保存到MySQL数据库 {DB_CONFIG['database']}.{TABLE_NAME}")
        print("=" * 60)
        
        return True
        
    except Exception as e:
        print(f"同步数据过程中发生错误：{e}")
        import traceback
        traceback.print_exc()
        return False


def download_single_stock_data(stock_code, stock_name=''):
    """
    下载单只股票历史数据并保存到MySQL数据库
    """
    print("=" * 60)
    print(f"开始同步股票数据：{stock_code}")
    print(f"日期范围：{DATA_START} 至 {DATA_END}")
    print("=" * 60)

    
    try:
        
        # 步骤1：下载历史数据
        print("\n步骤1：下载历史数据...")
        try:
            xtdata.download_history_data(
                stock_code=stock_code,
                period='1d',
                start_time=DATA_START
            )
            print("下载完成，等待数据写入...")
            time.sleep(2)
        except Exception as e:
            print(f"下载数据时出现警告：{e}")
            print("继续尝试获取数据...")
        
        # 步骤2：获取历史数据
        print("\n步骤2：获取历史数据...")
        df = process_stock_data(stock_code)
        
        if df is None or df.empty:
            print("错误：无法获取历史数据")
            return False
        
        print(f"成功获取 {len(df)} 条历史数据")
        print(f"数据日期范围：{df['date'].iloc[0].strftime('%Y-%m-%d')} 至 {df['date'].iloc[-1].strftime('%Y-%m-%d')}")
        
        # 步骤3：保存数据到MySQL数据库
        print("\n步骤3：保存数据到MySQL数据库...")
        affected_rows = insert_stock_data(df, stock_code, stock_name)
        
        # 显示数据预览
        print("\n数据预览（前5行）：")
        print(df.head().to_string(index=False))
        print("\n数据预览（后5行）：")
        print(df.tail().to_string(index=False))
        
        # 显示数据统计
        print("\n数据统计信息：")
        print(f"  总记录数：{len(df)}")
        print(f"  新增记录数：{affected_rows}")
        print(f"  收盘价范围：{df['close'].min():.2f} - {df['close'].max():.2f}")
        if 'volume' in df.columns:
            print(f"  成交量范围：{df['volume'].min():,.0f} - {df['volume'].max():,.0f}")
        
        print("\n" + "=" * 60)
        print("数据同步完成!")
        print(f"数据已保存到MySQL数据库 {DB_CONFIG['database']}.{TABLE_NAME}")
        print("=" * 60)
        
        return True
        
    except Exception as e:
        print(f"同步数据过程中发生错误：{e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    if SYNC_ALL_STOCKS:
        # 同步全量A股数据
        result = download_all_stocks_data()
    else:
        # 同步单只股票数据（示例：贵州茅台）
        result = download_single_stock_data('000651.SZ', '格力电器')
    
    if result:
        print("\n提示：现在可以运行其他分析脚本进行策略分析")
    else:
        print("\n数据同步失败，请检查错误信息。")
