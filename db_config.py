# -*- coding: utf-8 -*-
"""
配置文件 - 从 .env 读取数据库连接和回测参数
"""
from pathlib import Path
import pymysql
from dotenv import dotenv_values

_env_path = Path(__file__).parent / '.env'
_env = dotenv_values(_env_path)


TABLE_NAME = "trade_stock_daily"
# 数据库配置
DB_CONFIG = {
    'host': _env.get('DB_HOST', 'localhost'),
    'user': _env.get('DB_USER', 'root'),
    'password': _env.get('DB_PASSWORD', ''),
    'database': _env.get('DB_DATABASE', 'trade_engine'),
    'port': int(_env.get('DB_PORT', '3306')),
    'charset': 'utf8mb4'
}

# 回测参数（可在 .env 中修改）
INITIAL_CASH = int(_env.get('BACKTEST_INITIAL_CASH', '1000000'))
COMMISSION = float(_env.get('BACKTEST_COMMISSION', '0.0002'))
POSITION_PCT = int(_env.get('BACKTEST_POSITION_PCT', '95'))

def get_connection():
    """获取数据库连接"""
    return pymysql.connect(**DB_CONFIG)


def insert_stock_data(df, stock_code, stock_name=''):
    """
    将数据插入数据库，忽略已存在的记录
    """
    if df.empty:
        return 0
    insert_sql = f"""
            INSERT IGNORE INTO {TABLE_NAME} 
            (stock_code, stock_name, date, open, high, low, close, volume, amount)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """

    data_tuples = []
    for _, row in df.iterrows():
        data_tuples.append((
            stock_code,
            stock_name,
            row['date'].strftime('%Y-%m-%d'),
            row.get('open'),
            row.get('high'),
            row.get('low'),
            row['close'],
            row.get('volume'),
            row.get('amount')
        ))

    affected = execute_many(insert_sql, data_tuples)
    return affected


def execute_query(sql, params=None):
    """执行查询，返回字典列表"""
    conn = get_connection()
    cursor = conn.cursor(pymysql.cursors.DictCursor)
    cursor.execute(sql, params or ())
    result = cursor.fetchall()
    cursor.close()
    conn.close()
    return result


def execute_update(sql, params=None):
    """执行单条更新/插入"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(sql, params or ())
    conn.commit()
    affected = cursor.rowcount
    cursor.close()
    conn.close()
    return affected


def execute_many(sql, data_list):
    """批量执行插入/更新"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.executemany(sql, data_list)
    conn.commit()
    affected = cursor.rowcount
    cursor.close()
    conn.close()
    return affected