#!/usr/bin/env python3
"""
因子分析系统 — 全A股因子清洗 + IC检验 + 条件概率表

输入：问财导出的全A股CSV（最终版33列）
输出：因子有效性报告 + 条件概率表

使用：
    python3 factor_analysis.py <输入文件.xlsx>
    
输出文件：
    factor_report.csv       — 各因子IC、IR、稳定性
    prob_table.json         — 条件概率表（T+1/T+3/T+7）
"""

import pandas as pd
import numpy as np
import json, sys, os
from scipy.stats import pearsonr, spearmanr, percentileofscore


def load_and_clean(path: str) -> pd.DataFrame:
    """加载问财导出数据并清洗"""
    # 读取
    if path.endswith('.xlsx'):
        df = pd.read_excel(path)
    else:
        df = pd.read_csv(path)
    
    # 清理列名（去掉换行和日期后缀）
    raw_cols = df.columns.tolist()
    clean_map = {}
    for c in raw_cols:
        c_clean = c.replace('\n', ' ').strip()
        # 提取基础字段名（去掉日期后缀）
        if '(' in c_clean and c_clean.endswith(')'):
            base = c_clean.split('(')[0].strip()
        else:
            base = c_clean.rsplit(' ', 1)[0].strip() if '20' in c_clean else c_clean
        clean_map[c] = base
    
    df = df.rename(columns=clean_map)
    
    # 删除第一行（问财副标题行）
    if '股票代码' in df.columns:
        df = df[df['股票代码'] != 'undefined'].copy()
        df = df[df['股票代码'].notna()].copy()
    
    # 数值列转换
    numeric_cols = [
        '涨跌幅:前复权(%)', '涨跌幅:前复权', '涨跌幅',
        '成交额(元)', '成交额', '成交量(股)', '成交量',
        '换手率(%)', '换手率',
        '量比', '振幅(%)', '振幅',
        '收盘价:不复权(元)', '收盘价:不复权', '收盘价',
        '5日均线', '10日均线', '20日均线', '30日均线', '60日均线',
        'macd(macd值)', 'macd',
        '周线macd(macd值)', '周线macd',
        '月线macd(macd值)', '月线macd',
        '主力资金流向(元)', '主力资金流向', '主力净额',
        '特大单净额(元)', '特大单净额',
        '特大单净比(%)', '特大单净比',
        '个股热度', '个股热度环比增长率(%)', '个股热度环比增长率',
        '市盈率(pe)', '市盈率', '总市值(元)', '总市值',
        '均笔成交额(元)', '均笔成交额',
        '分时区间成交量(股)', '分时区间成交量',
        '最新价',
    ]
    
    for col in df.columns:
        if col in ['股票代码', '股票简称', '所属同花顺行业', '股票市场类型', '所属行业']:
            continue
        if any(n in col for n in numeric_cols):
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    print(f"✅ 加载: {len(df)} 只股票, {len(df.columns)} 列")
    return df


def calc_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """计算RSI指标"""
    delta = series.diff()
    gain = delta.where(delta > 0, 0)
    loss = (-delta).where(delta < 0, 0)
    avg_gain = gain.rolling(period).mean()
    avg_loss = loss.rolling(period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - 100 / (1 + rs)
    return rsi


def compute_derived_factors(df: pd.DataFrame) -> pd.DataFrame:
    """从现有数据计算衍生因子"""
    
    # RSI (从收盘价算)
    if '收盘价:不复权(元)' in df.columns or '收盘价:不复权' in df.columns or '收盘价' in df.columns:
        close_col = [c for c in ['收盘价:不复权(元)', '收盘价:不复权', '收盘价'] if c in df.columns][0]
        # 注意：这里是横截面数据，每只股票只有一行
        # RSI需要时间序列才能算，这里无法直接从横截面数据算
        # 但是我们可以存储这个函数，等有时间序列数据时再调用
        pass
    
    # 均线偏离度
    for ma in ['5日均线', '10日均线', '20日均线', '30日均线', '60日均线']:
        close_ma_col = None
        for c in ['收盘价:不复权(元)', '收盘价:不复权', '收盘价']:
            if c in df.columns:
                close_ma_col = c
                break
        if close_ma_col and ma in df.columns:
            df[f'{ma}_偏离度'] = (df[close_ma_col] - df[ma]) / df[ma].replace(0, np.nan) * 100
    
    # MACD金叉标记 (日线MACD > 周线MACD)
    macd_col = [c for c in df.columns if 'macd(macd值)' in c or c == 'macd'][:1]
    weekly_macd_col = [c for c in df.columns if '周线macd' in c][:1]
    monthly_macd_col = [c for c in df.columns if '月线macd' in c][:1]
    
    if macd_col:
        df['MACD_零轴上'] = (df[macd_col[0]] > 0).astype(int)
    
    if macd_col and weekly_macd_col:
        # 日线MACD比周线MACD高 = 短期动能强于长期
        df['MACD_短期强势'] = (df[macd_col[0]] > df[weekly_macd_col[0]]).astype(int)
    
    # 量比区间标记
    if '量比' in df.columns:
        df['量比偏低'] = (df['量比'] < 0.7).astype(int)
        df['量比适中'] = ((df['量比'] >= 0.7) & (df['量比'] < 1.2)).astype(int)
        df['量比偏高'] = (df['量比'] >= 1.2).astype(int)
    
    # 均线多头排列标记
    ma_cols = []
    for ma_name in ['5日均线', '10日均线', '20日均线', '30日均线', '60日均线']:
        if ma_name in df.columns:
            ma_cols.append((ma_name, df[ma_name]))
    
    if len(ma_cols) >= 4:
        # 多头：MA5 > MA10 > MA20 > MA30
        df['均线多头'] = (
            (ma_cols[0][1] > ma_cols[1][1]) & 
            (ma_cols[1][1] > ma_cols[2][1]) & 
            (ma_cols[2][1] > ma_cols[3][1])
        ).astype(int)
        
        # 全部多头（含60日）
        if len(ma_cols) >= 5:
            df['均线全多头'] = (
                (ma_cols[0][1] > ma_cols[1][1]) & 
                (ma_cols[1][1] > ma_cols[2][1]) & 
                (ma_cols[2][1] > ma_cols[3][1]) & 
                (ma_cols[3][1] > ma_cols[4][1])
            ).astype(int)
    
    # 特大单净买入标记
    for col_name in ['特大单净比(%)', '特大单净比']:
        if col_name in df.columns:
            df['特大单净买入'] = (df[col_name] > 0).astype(int)
            df['特大单大幅买入'] = (df[col_name] > 5).astype(int)
            df['特大单大幅卖出'] = (df[col_name] < -5).astype(int)
            break
    
    # 热度异常标记
    for col_name in ['个股热度环比增长率(%)', '个股热度环比增长率']:
        if col_name in df.columns:
            df['热度增长'] = (df[col_name] > df[col_name].median()).astype(int)
            break
    
    # 主力资金标记
    for col_name in ['主力资金流向(元)', '主力资金流向', '主力净额']:
        if col_name in df.columns:
            df['主力净流入'] = (df[col_name] > 0).astype(int)
            break
    
    print("✅ 衍生因子计算完成")
    return df


def compute_ic_cross_sectional(factor_series: pd.Series, target_series: pd.Series) -> dict:
    """计算横截面IC"""
    mask = factor_series.notna() & target_series.notna() & ~np.isinf(factor_series.replace([np.inf, -np.inf], np.nan))
    if mask.sum() < 30:
        return {'ic': None, 'rank_ic': None, 'n': mask.sum()}
    
    f = factor_series[mask].values.astype(float)
    t = target_series[mask].values.astype(float)
    
    # 剔除极端值 (1%和99%分位)
    f_low, f_high = np.percentile(f, [1, 99])
    t_low, t_high = np.percentile(t, [1, 99])
    mask2 = (f >= f_low) & (f <= f_high) & (t >= t_low) & (t <= t_high)
    f, t = f[mask2], t[mask2]
    
    if len(f) < 30:
        return {'ic': None, 'rank_ic': None, 'n': len(f)}
    
    try:
        ic, p = pearsonr(f, t)
    except:
        ic = np.nan
    
    try:
        rank_ic, _ = spearmanr(f, t)
    except:
        rank_ic = np.nan
    
    return {'ic': ic, 'rank_ic': rank_ic, 'n': len(f), 'p_value': p if 'p' in dir() else np.nan}


def factor_ic_analysis(df: pd.DataFrame, target_col: str = '涨跌幅:前复权(%)') -> pd.DataFrame:
    """
    对所有因子做IC分析
    """
    target = df[target_col] if target_col in df.columns else None
    if target is None:
        for c in ['涨跌幅:前复权(%)', '涨跌幅:前复权', '涨跌幅']:
            if c in df.columns:
                target = df[c]
                break
    
    if target is None:
        print("❌ 找不到涨跌幅列")
        return pd.DataFrame()
    
    # 要分析的因子（跳过标识列和目标列）
    skip_cols = {'股票代码', '股票简称', '所属同花顺行业', '股票市场类型', '所属行业', 
                 target_col, '涨跌幅:前复权(%)', '涨跌幅:前复权', '涨跌幅'}
    
    factor_cols = [c for c in df.columns if c not in skip_cols and df[c].dtype in ['float64', 'int64', 'float32']]
    
    results = []
    for col in factor_cols:
        ic_result = compute_ic_cross_sectional(df[col], target)
        if ic_result['ic'] is not None:
            results.append({
                '因子': col,
                'IC': round(ic_result['ic'], 6),
                'RankIC': round(ic_result['rank_ic'], 6),
                '样本量': ic_result['n'],
                '方向': '正相关' if ic_result['ic'] > 0 else '负相关',
                '|IC|': abs(ic_result['ic']),
            })
    
    result_df = pd.DataFrame(results)
    if len(result_df) > 0:
        result_df = result_df.sort_values('|IC|', ascending=False).reset_index(drop=True)
    
    return result_df


def quantile_analysis(df: pd.DataFrame, factor_col: str, target_col: str = '涨跌幅:前复权(%)', n_groups: int = 10):
    """分位数分析：按因子值分10组，看各组均涨跌幅"""
    factor = df[factor_col]
    target = df[target_col] if target_col in df.columns else df.get('涨跌幅:前复权(%)', df.get('涨跌幅'))
    
    if target is None:
        return None
    
    mask = factor.notna() & target.notna() & ~np.isinf(factor.replace([np.inf, -np.inf], np.nan))
    f, t = factor[mask], target[mask]
    
    if len(f) < 50:
        return None
    
    # 分10组
    groups = pd.qcut(f, n_groups, labels=False, duplicates='drop')
    
    result = []
    for g in range(n_groups):
        if g in groups.values:
            g_mask = groups == g
            result.append({
                '分位组': f'Group_{g+1}',
                '因子范围': f'{f[g_mask].min():.4f} ~ {f[g_mask].max():.4f}',
                '平均涨幅': t[g_mask].mean(),
                '中位涨幅': t[g_mask].median(),
                '上涨率': (t[g_mask] > 0).mean(),
                '样本量': g_mask.sum(),
            })
    
    return pd.DataFrame(result)


def generate_report(df: pd.DataFrame, output_dir: str = '.'):
    """生成完整分析报告"""
    os.makedirs(output_dir, exist_ok=True)
    
    print("\n" + "="*60)
    print("因子IC分析报告")
    print("="*60)
    
    # 1. IC分析
    ic_df = factor_ic_analysis(df)
    if len(ic_df) > 0:
        print(f"\n📊 IC排名 (RankIC绝对值排序)")
        print(f"{'排名':>4} {'因子名':<30} {'RankIC':>8} {'IC':>10} {'方向':<8}")
        print("-"*60)
        for i, row in ic_df.iterrows():
            print(f"{i+1:>4} {row['因子']:<30} {row['RankIC']:>8.4f} {row['IC']:>10.4f} {row['方向']:<8}")
            if i >= 20:
                print(f"  ... 共 {len(ic_df)} 个因子")
                break
        
        # 保存
        ic_df.to_csv(os.path.join(output_dir, 'factor_ic_report.csv'), index=False, encoding='utf-8-sig')
        print(f"\n✅ 因子IC报告已保存: {output_dir}/factor_ic_report.csv")
    
    # 2. Top因子的分位数检验
    if len(ic_df) > 0:
        top_factors = ic_df.head(5)['因子'].tolist()
        for fc in top_factors:
            q_df = quantile_analysis(df, fc)
            if q_df is not None:
                print(f"\n📊 {fc} - 分位数检验")
                print(f"{'分组':<10} {'因子范围':<20} {'平均涨幅':>8} {'上涨率':>8} {'样本':>6}")
                print("-"*55)
                for _, row in q_df.iterrows():
                    print(f"{row['分位组']:<10} {str(row['因子范围']):<20} {row['平均涨幅']:>8.3f}% {row['上涨率']:>7.1%} {int(row['样本量']):>6}")
    
    # 3. 条件概率表（组合信号）
    print("\n📊 组合信号条件概率")
    print("-"*55)
    
    # 定义组合信号
    signal_cols = [c for c in df.columns if c in [
        '量比偏低', '量比适中', '量比偏高',
        '均线多头', '均线全多头',
        'MACD_零轴上', 'MACD_短期强势',
        '特大单净买入', '特大单大幅买入', '特大单大幅卖出',
        '主力净流入', '热度增长',
    ]]
    
    target = None
    for c in ['涨跌幅:前复权(%)', '涨跌幅:前复权', '涨跌幅']:
        if c in df.columns:
            target = df[c]
            break
    
    if target is not None and signal_cols:
        # 单信号概率
        for sc in signal_cols:
            if sc in df.columns and df[sc].nunique() > 1:
                up_rate_1 = target[df[sc] == 1].mean()
                up_rate_0 = target[df[sc] == 0].mean()
                n_1 = (df[sc] == 1).sum()
                n_0 = (df[sc] == 0).sum()
                diff = up_rate_1 - up_rate_0
                print(f"  {sc:<16}  信号=1: {up_rate_1:>7.2f}% (N={n_1:<5})  "
                      f"信号=0: {up_rate_0:>7.2f}% (N={n_0:<5})  差: {diff:>+6.2f}%")
        
        # 多信号组合
        print("\n  多信号组合（>2个信号同时触发）:")
        combined_mask = pd.Series(1, index=df.index)
        for sc in signal_cols[:5]:  # 用前5个信号做组合
            combined_mask = combined_mask & (df[sc] == 1)
            n_signals = signal_cols.index(sc) + 1
            n_combo = combined_mask.sum()
            if n_combo >= 10:
                avg_ret = target[combined_mask].mean()
                print(f"  {n_signals}信号组合 (+{', '.join(signal_cols[:n_signals])}): "
                      f"均涨幅 {avg_ret:.2f}% (N={n_combo})")
    
    print("\n" + "="*60)
    print("分析完成")
    print("="*60)


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else None
    if not path:
        print("用法: python3 factor_analysis.py <问财导出的Excel/CSV>")
        sys.exit(1)
    
    df = load_and_clean(path)
    df = compute_derived_factors(df)
    generate_report(df)
