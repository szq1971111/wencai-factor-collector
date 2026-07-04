#!/usr/bin/env python3
"""问财全量采集（单查询全字段 + 翻页）"""
import requests, json, csv, os, time
from datetime import datetime
from pywencai.headers import get_token

OUTPUT_DIR = r"C:\Users\1\因子数据"
cookies = {
    "other_uid": "Ths_iwencai_Xuangu_3zv4t2zber3koxbwcmoymf3qpcjwwsr0",
    "THSSESSID": "1422305e5ca494941aaa508090",
    "u_name": "szq_1971",
    "userid": "500169641",
    "ticket": "0fcfca0f6b34af2cd005166a7c09c1dc",
    "user_status": "0",
}

# 全字段查询
QUERY = ("不包括北交所股票 ,最新价,涨跌幅:前复权,成交额,成交量,换手率,量比,振幅,"
         "收盘价:不复权,5日均线,10日均线,20日均线,30日均线,60日均线,"
         "周线macd(macd值),月线macd(macd值),macd(macd值),"
         "主力净额,特大单净额,特大单净比,个股热度,个股热度环比增长率,"
         "市盈率,总市值,所属行业,均笔成交额")

_token = None
_token_time = 0

def get_tok():
    global _token, _token_time
    if not _token or time.time() - _token_time > 600:
        _token = get_token()
        _token_time = time.time()
    return _token


def query_page(question, page):
    """查一页，最多重试3次"""
    for _ in range(3):
        try:
            h = {"hexin-v": get_tok(), "User-Agent": "Mozilla/5.0",
                 "Content-Type": "application/x-www-form-urlencoded"}
            d = {"question": question, "source": "Ths_iwencai_Xuangu", "version": "2.0",
                 "secondary_intent": "stock", "perpage": "100", "page": str(page),
                 "add_info": '{"urp":{"scene":1,"company":1,"business":1},"contentType":"json","searchInfo":true}',
                 "log_info": '{"input_type":"click"}'}
            r = requests.post("https://www.iwencai.com/unifiedwap/unified-wap/v2/result/get-robot-data",
                              headers=h, cookies=cookies, data=d, timeout=30)
            resp = r.json()
            if resp.get("status_code") != 0:
                return None, resp.get("status_msg", f"code={resp.get('status_code')}")
            c = resp['data']['answer'][0]['txt'][0]['content']
            if isinstance(c, str): c = json.loads(c)
            rows = c['components'][0]['data']['datas']
            return rows, None
        except:
            time.sleep(1)
    return None, "fail"


def query_all(question):
    rows = []
    for p in range(1, 200):
        time.sleep(2)
        r, e = query_page(question, p)
        if r is None:
            print(f"\n  ⚠️ P{p}: {e[:40]}")
            break
        if not r: break
        rows.extend(r)
        n = len(rows)
        print(f"  P{p}: {len(r)}条 ({n})", end='\r')
        if len(r) < 100: break
    print()
    return rows


def collect():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"[{ts}] 开始")
    
    # 分两次查（全字段超chunk限制）
    q1 = ("不包括北交所股票 ,最新价,涨跌幅:前复权,成交额,成交量,换手率,量比,振幅,"
          "收盘价:不复权,5日均线,10日均线,20日均线,30日均线,60日均线")
    print("📡 Q1 行情+均线...")
    r1 = query_all(q1)
    
    if len(r1) < 100:
        print("❌ 无数据")
        return
    
    print("⏳ 等待30秒恢复限流...")
    time.sleep(30)
    
    q2 = ("不包括北交所股票 ,周线macd(macd值),月线macd(macd值),macd(macd值),"
          "主力净额,特大单净额,特大单净比,个股热度,个股热度环比增长率,"
          "市盈率,总市值,所属行业,均笔成交额")
    print("📡 Q2 MACD+资金+人气...")
    r2 = query_all(q2)
    
    # 合并
    m1 = {r.get("股票代码", r.get("code", "")): r for r in r1}
    m2 = {r.get("股票代码", r.get("code", "")): r for r in r2}
    merged = []
    for code in set(list(m1.keys()) + list(m2.keys())):
        row = {}
        if code in m1: row.update(m1[code])
        if code in m2: row.update(m2[code])
        merged.append(row)
    
    print(f"🔗 合并: {len(merged)}条 (Q1:{len(r1)} Q2:{len(r2)})")
    
    if len(merged) < 100:
        return
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    fp = os.path.join(OUTPUT_DIR, f"all_a_{ts}.csv")
    cols = list(merged[0].keys())
    with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(merged)
    
    print(f"\n🎉 {len(merged)}条, {len(cols)}列 → {fp}")
    for i, c in enumerate(cols, 1): print(f"  {i}. {c}")


if __name__ == '__main__':
    collect()
