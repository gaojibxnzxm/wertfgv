# 通用教务系统自动抢课脚本

基于 Playwright + Edge 远程调试的教务系统自动抢课脚本。

**核心思路**：不启动浏览器、不读密码，直接用调试端口连接你**已经手动登录好**的 Edge，远程操控抢课。完美避开滑块验证码等反爬机制。所有选择器和关键词都在 `config.json` 里配置，适配任何类似系统。

## 功能

- ✅ 自动点击左侧选课菜单，识别选课 iframe
- ✅ 到点前安静等待，到点后高频刷新课程列表
- ✅ 按关键词（课名/老师）匹配目标课程
- ✅ 自动点击行内选课按钮，处理弹窗确认
- ✅ 成功蜂鸣提醒，失败跳过继续
- ✅ 零密码、零验证码，全靠手动登录一次

## 环境要求

- Windows 10/11 + Microsoft Edge
- Python 3.9+

## 安装

```bash
pip install -r requirements.txt
```

## 使用

### 1. 配置 `config.json`

复制模板并修改：

```bash
# Windows
copy config.example.json config.json
# macOS/Linux
cp config.example.json config.json
```

**选课时间和目标课程**（必填）：

```json
{
    "target_courses": [
        { "course_name": "目标课程名关键词", "teacher": "" }
    ],
    "schedule": {
        "start_time": "YYYY-MM-DD HH:MM:SS",
        "preload_seconds": 60,
        "refresh_interval": 0.5,
        "max_runtime_minutes": 30
    }
}
```

| 字段 | 说明 |
|------|------|
| `target_courses[].course_name` | 课程名关键词，只要包含就匹配 |
| `target_courses[].teacher` | 可选，任课教师关键词 |
| `schedule.start_time` | **选课正式开放时间** |
| `schedule.preload_seconds` | 提前多少秒开始疯狂刷新 |
| `schedule.refresh_interval` | 刷新间隔（秒），建议 0.3~1 |
| `schedule.max_runtime_minutes` | 脚本最长运行时间 |

**站点适配**（默认值适用于大多数系统，特殊系统可改）：

```json
"site": {
    "menu_text": "选课",
    "menu_selector": "a.J_menuItem",
    "frame_keyword": "xkPage",
    "frame_fallback_keywords": ["xkgl", "xsdxk"],
    "row_selector": "tr",
    "btn_keywords": ["选课", "选此课", "立即选课", "加入", "报名"],
    "confirm_keywords": ["确定", "确认", "是"],
    "success_keywords": ["成功", "已选", "选课成功"],
    "fail_keywords": ["已满", "满员", "失败", "不可选"],
    "not_ready_keywords": ["没有可选", "可选的教学"]
}
```

| 字段 | 说明 |
|------|------|
| `menu_text` | 左侧菜单上的文字 |
| `menu_selector` | 菜单元素的 CSS 选择器 |
| `frame_keyword` | 选课 iframe URL 里的关键词 |
| `frame_fallback_keywords` | 备选关键词列表（全部匹配才算） |
| `row_selector` | 课程列表里每行的 CSS 选择器 |
| `btn_keywords` | 选课按钮上可能出现的文字 |

### 2. 用调试端口启动 Edge

**关掉所有 Edge**，然后按 `Win + R`，粘贴：

```
"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 "https://你的教务系统网址"
```

> 如果 Edge 装在 `C:\Program Files\Microsoft\Edge\...`（没有 x86），路径改一下。

### 3. 手动登录

在弹出的 Edge 里**正常登录**（账号密码 + 拖滑块验证码），**登录好后别关！**

### 4. 运行脚本

```bash
python auto_course.py
```

脚本会：

1. 连接你的 Edge（通过 `127.0.0.1:9222`）
2. 点左侧选课菜单进入选课 iframe
3. 安静等待到开始刷新时间
4. 高频刷新课程列表，匹配关键词，自动点选课
5. 抢到了蜂鸣 5 次报警

## 原理

```
你的 Edge（已登录 + --remote-debugging-port=9222）
    ↑ HTTP/CDP 协议
python auto_course.py（Playwright connect_over_cdp）
    → 按 menu_selector 定位选课菜单 → 点击
    → 按 frame_keyword 找选课 iframe
    → iframe.goto(url) 刷新课程列表
    → 在 row_selector 行里搜索 course_name 关键词
    → 点击 btn_keywords 匹配到的按钮
    → 处理 confirm_keywords 弹窗
```

## 常见问题

**Q: 为什么不直接用 Playwright 启动 Edge？**
A: 多数教务系统有滑块验证码，Playwright 启动的浏览器很容易被识别。手动登录一次后 cookie 就有了。

**Q: 调试端口怎么关？**
A: 直接关掉 Edge 就行，下次正常双击就恢复普通模式。

**Q: 脚本会关我的 Edge 吗？**
A: **绝对不会！** 脚本只是远程连接操控，你的 Edge 全程自己管。

**Q: 搜不到目标课程？**
A: 课程可能在不同类别下拉框里（公共必修/公共选修等），手动在 Edge 里切一下类别确认课程实际在哪个分类。或者 `frame_keyword` / `row_selector` 需要调整，用浏览器 F12 看一下元素结构。

**Q: 想适配不同的教务系统？**
A: 改 `config.example.json` 里的 `site` 部分就行。如果 iframe 识别逻辑不一样，调整 `frame_keyword` 和 `frame_fallback_keywords`。

## 安全

- 脚本**不保存密码、不读取密码**
- `config.json` 已被 `.gitignore` 忽略，不会被提交到 Git
- 只通过本地 `127.0.0.1:9222` 通信，外部无法访问
- Edge 调试端口是临时的，关 Edge 就失效

## License

MIT
