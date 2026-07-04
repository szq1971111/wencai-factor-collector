#!/usr/bin/env python3
"""
⭐ 方案A — Edge + Playwright 自动采集（推荐首选）
启动Edge → 等用户登录 → 每5分钟自动搜问财 → 保存CSV

周一使用：
    python3 wencai_collector.py --loop
    
首次运行会弹出Edge，登录问财专业版后自动继续。
后续Edge保持打开，每5分钟自动刷新查询。
"""
import asyncio, json, csv, os, sys
from datetime import datetime

OUTPUT_DIR = r"C:\Users\1\因子数据"
QUERY = ("不包括北交所股票 ,最新价,涨跌幅:前复权,成交额,成交量,换手率,量比,振幅,收盘价:不复权,"
         "5日均线,10日均线,20日均线,30日均线,60日均线,"
         "周线macd(macd值),月线macd(macd值),macd(macd值),"
         "主力净额,特大单净额,特大单净比,个股热度,个股热度环比增长率,"
         "市盈率,总市值,所属行业,均笔成交额")

# 简版URL（用于测试）
QUERY_URL = ("https://www.iwencai.com/screener/result?w="
             "不包括北交所股票 ,最新价,涨跌幅:前复权,成交额,成交量,换手率,量比,振幅,"
             "收盘价:不复权,5日均线,10日均线,20日均线,30日均线,60日均线,"
             "周线macd(macd值),月线macd(macd值),macd(macd值),"
             "主力净额,特大单净额,特大单净比,个股热度,个股热度环比增长率,"
             "市盈率,总市值,所属行业,均笔成交额 "
             "&querytype=stock")


async def collect(page, timestamp) -> bool:
    """执行一次采集，返回成功/失败"""
    try:
        await page.goto(QUERY_URL, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(10)
        
        body = await page.inner_text('body')
        if 'Nginx' in body or 'forbidden' in body:
            return False
        if '抱歉' in body and '未选出' in body:
            return False
        
        # 提取数据
        result = await page.evaluate("""() => {
            try {
                const s = window.store;
                if (!s || !s.state || !s.state.realData) return null;
                const keys = Object.keys(s.state.realData).sort((a,b)=>parseInt(a)-parseInt(b));
                return JSON.stringify(keys.map(k=>s.state.realData[k]));
            } catch(e) { return null; }
        }""")
        
        if not result:
            return False
        
        data = json.loads(result)
        if not data:
            return False
        
        # 保存
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        fp = os.path.join(OUTPUT_DIR, f"all_a_{timestamp}.csv")
        with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(data[0].keys()), extrasaction='ignore')
            w.writeheader()
            w.writerows(data)
        
        n = len(data)
        print(f"✅ [{timestamp}] {n}条 → {os.path.basename(fp)}")
        return True
    
    except Exception as e:
        print(f"⚠️ [{timestamp}] 采集异常: {e}")
        return False


async def main():
    from playwright.async_api import async_playwright
    
    loop_mode = '--loop' in sys.argv
    interval = int(sys.argv[sys.argv.index('--interval') + 1]) if '--interval' in sys.argv else 5
    
    print("=" * 50)
    print(f"⭐ 方案A: Edge自动采集")
    print(f"模式: {'🔄 ' + str(interval) + '分钟循环' if loop_mode else '▶️ 单次'}")
    print("=" * 50)
    
    pw = await async_playwright().__aenter__()
    
    # 启动Edge
    try:
        browser = await pw.chromium.connect_over_cdp("http://127.0.0.1:9222")
        print("✅ 连接到已有Edge")
        ctx = browser.contexts[0]
        page = await ctx.new_page()
    except:
        browser = await pw.chromium.launch(channel='msedge', headless=False)
        print("✅ Edge已启动")
        ctx = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = await ctx.new_page()
        
        # 打开问财等登录
        await page.goto("https://www.iwencai.com/", wait_until="domcontentloaded", timeout=30000)
        print("\n🔐 请在Edge窗口中登录问财专业版")
        print("   登录后程序自动继续...")
        
        for i in range(300):
            try:
                body = await page.inner_text('body')
                if '登录' not in body:
                    print("\n✅ 检测到登录")
                    break
            except:
                pass
            if i % 30 == 0:
                print(f"   等待中... {i}秒", end='\r')
            await asyncio.sleep(1)
    
    # 首次采集
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    ok = await collect(page, ts)
    print(f"首次采集: {'✅成功' if ok else '❌失败'}")
    
    # 循环模式
    if loop_mode:
        print(f"\n🔄 每{interval}分钟循环...")
        while True:
            await asyncio.sleep(interval * 60)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            await collect(page, ts)
    
    print("\n🏁 完成（Edge保持打开）")

if __name__ == '__main__':
    asyncio.run(main())
