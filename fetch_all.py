#!/usr/bin/env python3
"""问财全量采集 — 双查询+慢翻页"""
import requests, json, csv, os, time
from datetime import datetime
from pywencai.headers import get_token

OUT = r"C:\Users\1\因子数据"
cookies = {
    "other_uid": "Ths_iwencai_Xuangu_3zv4t2zber3koxbwcmoymf3qpcjwwsr0",
    "THSSESSID": "1422305e5ca494941aaa508090",
    "u_name": "szq_1971",
    "userid": "500169641",
    "ticket": "0fcfca0f6b34af2cd005166a7c09c1dc",
}

Q1 = ("不包括北交所股票 ,最新价,涨跌幅:前复权,成交额,成交量,换手率,量比,振幅,"
      "收盘价:不复权,5日均线,10日均线,20日均线,30日均线,60日均线")
Q2 = ("不包括北交所股票 ,周线macd(macd值),月线macd(macd值),macd(macd值),"
      "主力净额,特大单净额,特大单净比,个股热度,个股热度环比增长率,"
      "市盈率,总市值,所属行业,均笔成交额")


def query(question):
    rows = []
    for p in range(1, 200):
        time.sleep(5)
        for _ in range(3):
            try:
                h = {"hexin-v": get_token(), "User-Agent": "Mozilla/5.0",
                     "Content-Type": "application/x-www-form-urlencoded"}
                d = {"question": question, "source": "Ths_iwencai_Xuangu", "version": "2.0",
                     "secondary_intent": "stock", "perpage": "100", "page": str(p),
                     "add_info": '{"urp":{"scene":1,"company":1,"business":1},"contentType":"json","searchInfo":true}',
                     "log_info": '{"input_type":"click"}'}
                r = requests.post("https://www.iwencai.com/unifiedwap/unified-wap/v2/result/get-robot-data",
                                  headers=h, cookies=cookies, data=d, timeout=30)
                resp = r.json()
                if resp.get('status_code') != 0:
                    print(f"P{p}: {resp.get('status_msg','')[:30]}")
                    return rows
                ct = resp['data']['answer'][0]['txt'][0]['content']
                if isinstance(ct, str): ct = json.loads(ct)
                rr = ct['components'][0]['data']['datas']
                if not rr:
                    return rows
                rows.extend(rr)
                print(f"P{p}: {len(rr)}条 (累计{len(rows)})", end='\r')
                if len(rr) < 100:
                    print()
                    return rows
                break
            except Exception as e:
                time.sleep(3)
    return rows


r1 = query(Q1)
if r1:
    print(f"\n⏳ Q1完成: {len(r1)}条, 等30秒...")
    time.sleep(30)
    r2 = query(Q2)
    print(f"\nQ2完成: {len(r2)}条")
    
    m1 = {r.get("股票代码", r.get("code","")): r for r in r1}
    m2 = {r.get("股票代码", r.get("code","")): r for r in r2}
    merged = []
    for code in set(list(m1.keys())+list(m2.keys())):
        row = {}
        if code in m1: row.update(m1[code])
        if code in m2: row.update(m2[code])
        merged.append(row)
    
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs(OUT, exist_ok=True)
    fp = os.path.join(OUT, f"all_a_{ts}.csv")
    cols = list(merged[0].keys())
    with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(merged)
    print(f"\n🎉 {len(merged)}条, {len(cols)}列 → {fp}")
else:
    print("❌ 无数据")
