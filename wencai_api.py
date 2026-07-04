#!/usr/bin/env python3
"""问财全量采集 — Session + 全部cookie + 单查询"""
import requests, json, csv, os, time
from datetime import datetime
from pywencai.headers import get_token
from http.cookiejar import Cookie

OUTPUT_DIR = r"C:\Users\1\因子数据"

# 创建Session并设置所有cookies
sess = requests.Session()
cookie_data = [
    ("other_uid", "Ths_iwencai_Xuangu_3zv4t2zber3koxbwcmoymf3qpcjwwsr0", "www.iwencai.com"),
    ("THSSESSID", "1422305e5ca494941aaa508090", "www.iwencai.com"),
    ("u_ukey", "A10702B8689642C6BE607730E11E6E4A", ".iwencai.com"),
    ("u_name", "szq_1971", ".iwencai.com"),
    ("userid", "500169641", ".iwencai.com"),
    ("ticket", "0fcfca0f6b34af2cd005166a7c09c1dc", ".iwencai.com"),
    ("user_status", "0", ".iwencai.com"),
    ("cuc", "ju9hw1njzmni", ".iwencai.com"),
    ("v", "A7xgmZWT-gdXGc5bjq3nEXNWjVFrtWDf4ll0o5Y9yKeKYVLLvsUwbzJpRD_l", ".iwencai.com"),
    ("user", "MDpzenFfMTk3MTo6Tm9uZTo1MDA6NTEwMTY5NjQxOjUsMSw0MDs2LDEsNDA7NywxMTExMTExMTExMTAsNDA7OCwxMTExMDExMTAwMDAxMTExMTAwMTAwMTAwMTAwMDAwMCw0MDszMywwMDAxMDAwMDAwMDAsMjg1OzM2LDEwMDExMTExMDAwMDExMDAxMDExMTExMSwyODU7NDYsMDAwMDExMTExMDAwMDAxMTExMTExMTExLDI4NTs1MSwxMTAwMDAwMDAwMDAwMDAwLDI4NTs1OCwwMDAwMDAwMDAwMDAwMDAwMSwyODU7NzgsMSwyODU7ODcsMDAwMDAwMDAwMDAwMDAwMDAwMDEwMDAwLDI4NTsxMTksMDAwMDAwMDAwMDAwMDAwMDAwMTAxMDAwMDAwMDAwMDAwMDAwMDAwMDAsMjg1OzEyNSwxMSwyODU7MTMwLDEwMTAwMDAwMDAxMDAsMjg1OzQ0LDExLDQwOzEsMTAxLDQwOzIsMSw0MDszLDEsNDA7MTAyLDEsNDA6MjQ6Ojo1MDAxNjk2NDE6MTc4Mjk5OTE0NTo6OjE1NzEyOTg3ODA6NjA0ODAwOjA6MTM2YTFlNjk0ZDg3YjQyNWQwYjBmMTdhYzVkMjk1ODYxOmRlZmF1bHRfNTow", ".iwencai.com"),
]
for name, value, domain in cookie_data:
    sess.cookies.set(name, value, domain=domain, path="/")

# 先访问首页建立会话
sess.get("https://www.iwencai.com/", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)

QUERY = ("不包括北交所股票 ,最新价,涨跌幅:前复权,成交额,成交量,换手率,量比,振幅,"
         "收盘价:不复权,5日均线,10日均线,20日均线,30日均线,60日均线,"
         "周线macd(macd值),月线macd(macd值),macd(macd值),"
         "主力净额,特大单净额,特大单净比,个股热度,个股热度环比增长率,"
         "市盈率,总市值,所属行业,均笔成交额")


def query_all(question):
    """翻页拉全量"""
    all_rows = []
    headers = {"hexin-v": get_token(), "User-Agent": "Mozilla/5.0",
               "Content-Type": "application/x-www-form-urlencoded"}
    
    for page in range(1, 200):
        time.sleep(0.3)
        
        for _ in range(3):
            try:
                data = {
                    "question": question, "source": "Ths_iwencai_Xuangu", "version": "2.0",
                    "secondary_intent": "stock", "perpage": "100", "page": str(page),
                    "add_info": '{"urp":{"scene":1,"company":1,"business":1},"contentType":"json","searchInfo":true}',
                    "log_info": '{"input_type":"click"}',
                }
                r = sess.post(
                    "https://www.iwencai.com/unifiedwap/unified-wap/v2/result/get-robot-data",
                    headers=headers, data=data, timeout=30
                )
                resp = r.json()
                if resp.get("status_code") != 0:
                    print(f"\n  ⚠️ 第{page}页: {resp.get('status_msg','')}")
                    return all_rows
                
                content = resp['data']['answer'][0]['txt'][0]['content']
                if isinstance(content, str):
                    content = json.loads(content)
                rows = content['components'][0]['data']['datas']
                
                if not rows:
                    print(f"\n  ✅ 共{len(all_rows)}条")
                    return all_rows
                
                all_rows.extend(rows)
                print(f"  📄 P{page}: {len(rows)}条 (累计{len(all_rows)})", end='\r')
                
                if len(rows) < 100:
                    print(f"\n  ✅ 共{len(all_rows)}条")
                    return all_rows
                break
            except Exception as e:
                time.sleep(1)
    
    return all_rows


def collect():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"\n[{ts}] 开始")
    
    # 试全字段查询（带user cookie，可能过）
    print("📡 查全字段...")
    rows = query_all(QUERY)
    
    if len(rows) < 100:
        # 全字段失败，分两次查
        print("分两次查询...")
        q1 = ("不包括北交所股票 ,最新价,涨跌幅:前复权,成交额,成交量,换手率,量比,振幅,"
              "收盘价:不复权,5日均线,10日均线,20日均线,30日均线,60日均线,"
              "开盘价:不复权,最高价:不复权,最低价:不复权")
        q2 = ("不包括北交所股票 ,周线macd(macd值),月线macd(macd值),macd(macd值),"
              "主力净额,特大单净额,特大单净比,个股热度,个股热度环比增长率,"
              "市盈率,总市值,所属行业,均笔成交额")
        r1 = query_all(q1)
        r2 = query_all(q2)
        # 按code合并
        m1 = {r.get("股票代码", r.get("code", "")): r for r in r1}
        m2 = {r.get("股票代码", r.get("code", "")): r for r in r2}
        merged = []
        for code in set(list(m1.keys()) + list(m2.keys())):
            row = {}
            if code in m1: row.update(m1[code])
            if code in m2: row.update(m2[code])
            row["股票代码"] = code
            merged.append(row)
        rows = merged
    
    if len(rows) < 100:
        print("❌ 数据太少")
        return
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    fp = os.path.join(OUTPUT_DIR, f"all_a_{ts}.csv")
    cols = list(rows[0].keys())
    with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)
    
    print(f"\n🎉 {len(rows)}条, {len(cols)}列 → {fp}")
    for i, c in enumerate(cols, 1):
        print(f"  {i}. {c}")


if __name__ == '__main__':
    collect()
