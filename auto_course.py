# -*- coding: utf-8 -*-
"""
通用教务系统自动抢课脚本 (Generic Course Grabber)

基于 Playwright + Edge 远程调试连接，可适配任何使用 iframe 加载选课页面的系统。

用法:
  1. 复制 config.example.json 为 config.json，修改选择器和关键词
  2. 用 --remote-debugging-port 参数启动 Edge
  3. 手动登录教务系统（含滑块验证码）
  4. python auto_course.py
"""

import json
import re
import time
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path


class C:
    G = '\033[92m'
    Y = '\033[93m'
    R = '\033[91m'
    CY = '\033[96m'
    B = '\033[1m'
    X = '\033[0m'


def log(m, color=None):
    ts = datetime.now().strftime("%H:%M:%S")
    prefix = f"[{ts}] "
    if color:
        print(f"{color}{prefix}{m}{C.X}", flush=True)
    else:
        print(f"{prefix}{m}", flush=True)


def beep(n=3):
    try:
        import winsound
        for _ in range(n):
            winsound.Beep(800, 300)
            time.sleep(0.2)
    except ImportError:
        pass


def load_config():
    config_path = Path(__file__).parent / "config.json"
    if not config_path.exists():
        log("找不到 config.json！", C.R)
        log("  复制 config.example.json 为 config.json 后修改", C.Y)
        if sys.platform == "win32":
            log("  copy config.example.json config.json", C.Y)
        else:
            log("  cp config.example.json config.json", C.Y)
        sys.exit(1)

    with open(config_path, encoding="utf-8") as f:
        raw = f.read()
    clean = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', raw)
    return json.loads(clean)


def find_course_frame(browser, site_cfg):
    """按关键词在所有 frame 中找选课 iframe"""
    primary_keyword = site_cfg.get("frame_keyword", "")
    fallback_keywords = site_cfg.get("frame_fallback_keywords", [])

    for pg in browser.contexts[0].pages:
        for f in pg.frames:
            url = f.url
            if primary_keyword and primary_keyword in url:
                return pg, f
            if all(k in url for k in fallback_keywords):
                return pg, f
    return None, None


def goto_course_page(page, site_cfg):
    """点击左侧选课菜单"""
    menu_text = site_cfg.get("menu_text", "选课")
    menu_selector = site_cfg.get("menu_selector", "a.J_menuItem")
    try:
        menu_el = page.locator(f"{menu_selector}:has-text('{menu_text}')").first
        if menu_el.is_visible():
            menu_el.click()
            time.sleep(2)
            return True
    except Exception as e:
        log(f"点菜单失败: {e}", C.R)
    return False


def main():
    print()
    print("=" * 50)
    print("  通用教务系统 自动抢课脚本")
    print("  远程连接你的 Edge 不要关窗口！")
    print("=" * 50)
    print()

    cfg = load_config()
    site_cfg = cfg.get("site", {})
    schedule_cfg = cfg["schedule"]
    targets = cfg["target_courses"]
    cdp_url = cfg.get("browser", {}).get("cdp_url", "http://127.0.0.1:9222")

    # 选择器配置
    row_selector = site_cfg.get("row_selector", "tr")
    btn_keywords = site_cfg.get("btn_keywords", ["选课"])
    confirm_keywords = site_cfg.get("confirm_keywords", ["确定", "确认"])
    success_keywords = site_cfg.get("success_keywords", ["成功", "已选"])
    fail_keywords = site_cfg.get("fail_keywords", ["已满", "满员"])
    not_ready_keywords = site_cfg.get("not_ready_keywords", ["没有可选", "可选的教学"])

    start_time = datetime.strptime(schedule_cfg["start_time"], "%Y-%m-%d %H:%M:%S")
    preload = schedule_cfg["preload_seconds"]
    refresh_interval = schedule_cfg["refresh_interval"]
    max_runtime = schedule_cfg["max_runtime_minutes"]

    now = datetime.now()
    preload_time = start_time - timedelta(seconds=preload)
    end_time = now + timedelta(minutes=max_runtime)

    log("=" * 50, C.B)
    log("抢课脚本启动！", C.B + C.G)
    log(f"   选课时间:   {start_time.strftime('%Y-%m-%d %H:%M:%S')}", C.CY)
    log(f"   开始刷新:   {preload_time.strftime('%H:%M:%S')} (提前{preload}秒)", C.CY)
    log(f"   刷新间隔:   {refresh_interval} 秒", C.CY)
    log(f"   最长运行:   {max_runtime} 分钟", C.CY)
    log(f"   目标课程:   {[t['course_name'] for t in targets]}", C.CY)
    log("=" * 50, C.B)

    try:
        urllib.request.urlopen(cdp_url, timeout=2)
        log(f"调试端口 {cdp_url} 正常", C.G)
    except Exception:
        log(f"连接不上 Edge 调试端口 {cdp_url}！", C.R)
        log("   请按 README.md 的步骤用调试参数启动 Edge", C.Y)
        return

    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

    with sync_playwright() as p:
        log("正在连接 Edge...", C.CY)
        browser = p.chromium.connect_over_cdp(cdp_url)
        page = browser.contexts[0].pages[-1]
        log("已连接！", C.G)

        log("正在进入选课页面...", C.CY)
        goto_course_page(page, site_cfg)
        time.sleep(2)

        _, course_frame = find_course_frame(browser, site_cfg)
        if not course_frame:
            log("没找到选课 iframe，重新点菜单...", C.Y)
            goto_course_page(page, site_cfg)
            time.sleep(2)
            _, course_frame = find_course_frame(browser, site_cfg)

        if course_frame:
            log("找到选课 iframe", C.G)
            log(f"   URL: {course_frame.url}", C.CY)
        else:
            log("怎么都找不到选课 iframe", C.R)
            log("   你手动在 Edge 里点一下左侧菜单的「选课」", C.Y)
            return

        now = datetime.now()
        if now < preload_time:
            wait_sec = (preload_time - now).total_seconds()
            log(f"距离开始刷新还有 {wait_sec:.0f} 秒（{wait_sec/60:.1f} 分钟），安静等待中...", C.Y)
            last_print = now
            while datetime.now() < preload_time:
                time.sleep(1)
                remaining = (preload_time - datetime.now()).total_seconds()
                if remaining <= 60:
                    sys.stdout.write(f"\r   最后倒计时: {int(remaining)}s  ")
                    sys.stdout.flush()
                elif (datetime.now() - last_print).total_seconds() >= 300:
                    last_print = datetime.now()
                    log(f"   还剩 {remaining/60:.1f} 分钟，继续等...", C.CY)
            if (preload_time - datetime.now()).total_seconds() <= 0:
                print()

        log("开始抢课！", C.B + C.G)

        attempt = 0
        grabbed = []

        while datetime.now() < end_time:
            attempt += 1

            remaining_targets = [t for t in targets if t["course_name"] not in grabbed]
            if not remaining_targets:
                log("全部抢到！！！", C.B + C.G)
                beep(5)
                break

            try:
                frame_url = course_frame.url
                try:
                    course_frame.goto(frame_url, wait_until="domcontentloaded", timeout=10000)
                except Exception:
                    _, course_frame = find_course_frame(browser, site_cfg)
                    if course_frame:
                        course_frame.goto(frame_url, wait_until="domcontentloaded", timeout=10000)
                time.sleep(0.3)

                if attempt % 10 == 0:
                    status = ", ".join(grabbed) if grabbed else "无"
                    log(f"第 {attempt} 次刷新 | 已抢: {status}", C.CY)

                frame_html = course_frame.content()

                if any(k in frame_html for k in not_ready_keywords):
                    if attempt % 30 == 0:
                        log("   还没到选课时间...", C.Y)
                    time.sleep(refresh_interval)
                    continue

                for course in remaining_targets:
                    keyword = course["course_name"]
                    teacher = course.get("teacher", "")

                    if keyword not in frame_html:
                        continue
                    if teacher and teacher not in frame_html:
                        continue

                    log(f"发现课程：「{keyword}」", C.Y)

                    try:
                        row = course_frame.locator(f"{row_selector}:has-text('{keyword}')").first

                        clicked = False
                        for btn_text in btn_keywords:
                            try:
                                btn = row.get_by_text(btn_text, exact=False).first
                                if btn and btn.is_visible():
                                    btn.click()
                                    clicked = True
                                    log(f"   已点行内「{btn_text}」", C.CY)
                                    time.sleep(0.8)
                                    break
                            except Exception:
                                continue

                        if not clicked:
                            for sel in ["button", "a"]:
                                try:
                                    el = row.locator(sel).first
                                    if el and el.is_visible():
                                        el.click()
                                        clicked = True
                                        log(f"   已点行内 <{sel}>", C.CY)
                                        time.sleep(0.8)
                                        break
                                except Exception:
                                    continue

                        if clicked:
                            for confirm_text in confirm_keywords:
                                try:
                                    cb = course_frame.get_by_text(confirm_text, exact=True).first
                                    if cb and cb.is_visible():
                                        cb.click()
                                        log(f"   已点弹窗「{confirm_text}」", C.CY)
                                        time.sleep(0.5)
                                        break
                                except Exception:
                                    pass

                            final_html = course_frame.content()
                            if any(k in final_html for k in success_keywords):
                                log(f"成功抢到「{keyword}」！", C.B + C.G)
                                grabbed.append(keyword)
                                beep(5)
                            elif any(k in final_html for k in fail_keywords):
                                log(f"   「{keyword}」已满", C.R)
                            else:
                                log(f"   已点击，继续监控...", C.Y)
                        else:
                            log(f"   找到「{keyword}」但行内没找到按钮", C.R)

                    except Exception as e:
                        log(f"   「{keyword}」异常: {e}", C.R)

            except PWTimeout:
                log("   刷新超时", C.Y)
            except Exception as e:
                log(f"   错误: {e}", C.R)
                _, course_frame = find_course_frame(browser, site_cfg)
                if not course_frame:
                    goto_course_page(page, site_cfg)
                    time.sleep(2)
                    _, course_frame = find_course_frame(browser, site_cfg)

            time.sleep(refresh_interval)

        if grabbed:
            log(f"\n抢到的课程: {', '.join(grabbed)}", C.B + C.G)
        else:
            log("\n没抢到任何课程", C.R)

        browser.close()
        log("脚本结束。", C.CY)


if __name__ == "__main__":
    main()
