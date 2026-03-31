# -*- coding: utf-8 -*-
"""
基本面选股 - 筛选1（通用版）
与 多因子选股-筛选.py 相同，5 层漏斗 + 绝对阈值，简单输出达标股票。

筛选条件（5 层）：
  1. ROE >= 15%
  2. 净利润同比 >= 10%
  3. 毛利率 >= 30%
  4. 资产负债率 <= 60%
  5. 经营现金流/营收 >= 10%

输入：MySQL 数据库 trade_stock_financial 表
输出：data/stock_fina_selected_QMT.csv

运行：python Fundamental-Analysis.py
"""
import os
import sys
import pandas as pd
from db_config import get_connection, DB_CONFIG

# Windows 控制台 UTF-8 输出
if sys.platform == 'win32' and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# ============================================================
# 配置（可按需调整阈值）
# ============================================================
ROE_MIN = 15
NETPROFIT_YOY_MIN = 10
GROSSPROFIT_MARGIN_MIN = 30
DEBT_TO_ASSETS_MAX = 60
OCF_TO_REVENUE_MIN = 10

TABLE_NAME = 'trade_stock_financial'
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
OUTPUT_FILE = os.path.join(DATA_DIR, "stock_fina_selected_QMT.csv")


def fetch_financial_data():
    """
    从数据库查询符合条件的财务数据
    """
    
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # 直接在SQL中应用所有筛选条件
        query = f"""
        WITH ranked_data AS (
            SELECT 
                stock_code,
                report_date,
                roe,
                gross_margin,
                debt_ratio,
                operating_cashflow,
                revenue,
                 -- 计算净利润同比增长率
                CASE 
                    WHEN LAG(net_profit) OVER (
                        PARTITION BY stock_code 
                        ORDER BY report_date
                    ) IS NOT NULL
                    AND LAG(net_profit) OVER (
                        PARTITION BY stock_code 
                        ORDER BY report_date
                    ) != 0
                    THEN ROUND(
                        (net_profit - LAG(net_profit) OVER (
                            PARTITION BY stock_code 
                            ORDER BY report_date
                        )) * 100.0 / 
                        ABS(LAG(net_profit) OVER (
                            PARTITION BY stock_code 
                            ORDER BY report_date
                        )), 2
                    )
                    ELSE NULL
                END AS net_profit_yoy,  -- 净利润同比增长率(%)
                CASE 
                    WHEN revenue IS NOT NULL 
                         AND revenue > 0 
                         AND operating_cashflow IS NOT NULL
                    THEN operating_cashflow * 1.0 / revenue * 100
                    ELSE NULL 
                END AS ocf_to_revenue_min,
                -- 为每个股票按报告期倒序排名
                ROW_NUMBER() OVER (
                    PARTITION BY stock_code 
                    ORDER BY report_date DESC
                ) AS rn
            FROM {TABLE_NAME}
            WHERE 1=1
                -- 基础数据校验
                AND roe IS NOT NULL
                AND gross_margin IS NOT NULL
                AND debt_ratio IS NOT NULL
                AND operating_cashflow IS NOT NULL
                AND revenue IS NOT NULL
        )
        SELECT 
            stock_code,
            report_date,
            roe,
            gross_margin,
            debt_ratio,
            operating_cashflow,
            revenue,
            ocf_to_revenue_min,
            net_profit_yoy
        FROM ranked_data
        WHERE rn = 1  -- 只取每个股票最近一期
            AND roe >= {ROE_MIN}
            AND gross_margin >= {GROSSPROFIT_MARGIN_MIN}
            AND debt_ratio <= {DEBT_TO_ASSETS_MAX}
            AND ocf_to_revenue_min >= {OCF_TO_REVENUE_MIN}
            AND net_profit_yoy >= {NETPROFIT_YOY_MIN}
        ORDER BY roe DESC, stock_code
        """
        
        cursor.execute(query)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        if not rows:
            print(f"警告：数据库中没有符合条件的数据")
            return None
        
        # 转换为 DataFrame
        df = pd.DataFrame(rows, columns=columns)
        print(f"从数据库查询到 {len(df)} 只符合条件的股票")
        
        return df
        
    except Exception as e:
        print(f"查询数据库失败：{e}")
        if conn:
            conn.close()
        return None


def main():
    print("基本面选股 - 筛选1（通用版）")
    print(f"ROE >= {ROE_MIN}%  |  净利润同比 >= {NETPROFIT_YOY_MIN}%  |  毛利率 >= {GROSSPROFIT_MARGIN_MIN}%")
    print(f"资产负债率 <= {DEBT_TO_ASSETS_MAX}%  |  经营现金流/营收 >= {OCF_TO_REVENUE_MIN}%")
    print("-" * 60)

    # 从数据库查询符合条件的数据
    selected = fetch_financial_data()
    if selected is None or selected.empty:
        print("错误：无法获取符合条件的财务数据")
        return

    # 创建输出目录
    os.makedirs(DATA_DIR, exist_ok=True)
    
    selected.to_csv(OUTPUT_FILE, index=False, encoding='utf-8-sig')
    print(f"\n筛选完成：共 {len(selected)} 只股票达标")
    print(f"已保存：{OUTPUT_FILE}")

    if len(selected) > 0:
        print("\n" + "=" * 60)
        print("达标股票（按 ROE 排序）：")
        print("=" * 60)
        disp_cols = ['stock_code', 'report_date', 'roe', 'gross_margin',
                     'debt_ratio', 'operating_cashflow', 'revenue', 'ocf_to_revenue_min', 'net_profit_yoy']
        disp_cols = [c for c in disp_cols if c in selected.columns]
        print(selected[disp_cols].head(20).to_string(index=False))

    return OUTPUT_FILE


if __name__ == "__main__":
    main()
