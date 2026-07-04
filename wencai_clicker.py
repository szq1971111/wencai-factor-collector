#!/usr/bin/env python3
"""
⭐ 方案B — PyAutoGUI 鼠标点击器（备选，防检测）
模拟人工操作：鼠标点击问财页面的按钮 → 搜索 → 排序 → 导数据

周一使用前先校准坐标：
    python3 wencai_clicker.py --calibrate
    
校准完坐标后运行循环：
    python3 wencai_clicker.py --loop --interval 5
    
依赖：pip install pyautogui pillow opencv-python
"""
import pyautogui
import time, json, os, sys, subprocess
from datetime import datetime

pyautogui.FAILSAFE = True  # 鼠标移到左上角紧急停止
pyautogui.PAUSE = 0.5      # 每次操作后等0.5秒

CONFIG_FILE = r"C:\Users\1\因子数据\clicker_config.json"
OUTPUT_DIR = r"C:\Users\1\因子数据"

# 默认坐标（周一运行后校准替换）
DEFAULT_CONFIG = {
    "搜索框": {"x": 480, "y": 140},       # 问财首页搜索框
    "搜索按钮": {"x": 600, "y": 140},      # 搜索按钮
    "股票代码排序": {"x": 100, "y": 260},  # 结果页"股票代码"表头
    "导数据按钮": {"x": 1800, "y": 60},   # 导数据按钮
    "导数据确认": {"x": 960, "y": 540},   # 导出确认框
    "下载保存": {"x": 960, "y": 620},     # 保存按钮
    # 搜索框输入文本
    "问句": ("不包括北交所股票 ,最新价,涨跌幅:前复权,成交额,成交量,换手率,量比,振幅,"
             "收盘价:不复权,5日均线,10日均线,20日均线,30日均线,60日均线,"
             "周线macd(macd值),月线macd(macd值),macd(macd值),"
             "主力净额,特大单净额,特大单净比,个股热度,个股热度环比增长率,"
             "市盈率,总市值,所属行业,均笔成交额"),
    "排序后等待": 3,     # 排序后等几秒
    "搜索后等待": 10,    # 搜索后等数据加载
    "导出后等待": 5,     # 导出后等下载完成
}


def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    return dict(DEFAULT_CONFIG)


def save_config(config: dict):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    print(f"✅ 配置已保存: {CONFIG_FILE}")


def calibrate():
    """交互式校准 — 移动鼠标到各位置按空格记录"""
    print("=" * 50)
    print("🖱️ 点击器坐标校准")
    print("将鼠标移到目标位置，按 空格键 记录坐标")
    print("按 Q 退出校准")
    print("=" * 50)
    
    import msvcrt
    import keyboard
    
    config = load_config()
    targets = ["搜索框", "搜索按钮", "股票代码排序", "导数据按钮"]
    
    for target in targets:
        input(f"\n将鼠标移到 [{target}] 位置，然后按 Enter...")
        x, y = pyautogui.position()
        config[target] = {"x": x, "y": y}
        print(f"   ✅ {target} → ({x}, {y})")
    
    # 保存
    save_config(config)
    print("\n✅ 校准完成！可以运行 --loop 模式了")


def click(name: str, config: dict):
    """点击指定位置"""
    pos = config.get(name)
    if not pos:
        print(f"⚠️ 未找到坐标: {name}")
        return False
    pyautogui.click(pos['x'], pos['y'])
    return True


def type_text(text: str):
    """输入文本"""
    pyautogui.hotkey('ctrl', 'a')
    time.sleep(0.3)
    pyautogui.write(text, interval=0.05)


def do_collect(config: dict) -> bool:
    """执行一次采集"""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"\n[{ts}] 开始采集...")
    
    try:
        # 第1步：点击搜索框
        click("搜索框", config)
        time.sleep(0.5)
        
        # 第2步：输入问句
        query = config.get("问句", "")
        type_text(query)
        time.sleep(1)
        
        # 第3步：按回车搜索
        pyautogui.press('enter')
        wait_time = config.get("搜索后等待", 10)
        print(f"⏳ 等待数据加载 {wait_time}秒...")
        time.sleep(wait_time)
        
        # 第4步：点击股票代码排序
        click("股票代码排序", config)
        time.sleep(config.get("排序后等待", 3))
        
        # 第5步：点击导数据
        click("导数据按钮", config)
        time.sleep(config.get("导出后等待", 5))
        
        print(f"✅ [{ts}] 采集完成")
        return True
        
    except pyautogui.FailSafeException:
        print("⛔ 安全停止（鼠标移到左上角）")
        return False
    except Exception as e:
        print(f"⚠️ [{ts}] 异常: {e}")
        return False


def main():
    if '--calibrate' in sys.argv:
        calibrate()
        return
    
    config = load_config()
    loop_mode = '--loop' in sys.argv
    interval = int(sys.argv[sys.argv.index('--interval')+1]) if '--interval' in sys.argv else 5
    
    print("=" * 50)
    print("⭐ 方案B: PyAutoGUI鼠标点击器")
    print(f"模式: {'🔄 ' + str(interval) + '分钟循环' if loop_mode else '▶️ 单次'}")
    print(f"坐标: {config.get('搜索框', '未校准')}")
    print("=" * 50)
    
    # 首次采集
    do_collect(config)
    
    # 循环
    if loop_mode:
        print(f"\n🔄 每{interval}分钟循环（鼠标移到左上角可停止）...")
        while True:
            for i in range(interval * 60, 0, -1):
                if i % 30 == 0:
                    print(f"   下次采集倒计时: {i}秒", end='\r')
                time.sleep(1)
            do_collect(config)
    
    print("🏁 完成")


if __name__ == '__main__':
    main()
