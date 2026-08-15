# krinject

> 向 X11 窗口注入键盘事件，解决**老 CEF（Chromium Embedded Framework）登录页在 Linux/Wayland/XWayland 下收不到键盘输入**的问题。
>
> 专为 **《鸣潮》bilibili 服**旧版登录页编写，也可用于其他同类老 CEF 登录窗口。
>
> [English README](README_en.md)

---

## 背景

《鸣潮》（Wuthering Waves，简称 wuwa）bilibili 服的登录页由**旧版 CEF 内嵌浏览器**渲染。在 Windows 下没有问题，但在 Linux（Wayland 合成器 + XWayland）下，这个登录窗口声明了 `Client accepts input or input focus: False`，导致：

- 窗口管理器永远不会把 X 键盘焦点给它
- `_NET_ACTIVE_WINDOW` 始终为 0，Wine/Proton 也认为没有活动窗口
- **所有键盘输入全部丢失**：真实键盘、XTEST（xdotool）、wtype 都不行

> 注：bilibili 其实上线过新技术栈的新版登录页，wuwa 曾短暂使用过一次，但后来又回退到了旧版——所以这个问题至今困扰 Linux 玩家。

## 原理

用 `XSendEvent` 把伪造的 `KeyPress/KeyRelease` 事件**直接发给登录窗口**，绕过 X 焦点路由（这是唯一能到达老 CEF 的通道）。同时：

1. **重置 Shift 状态**：老 CEF 内部自己维护修饰键状态、无视事件里的 `state` 字段；Shift 一旦"卡住"，数字会变成符号（`1→!`、`3→#`、`0→)`）。注入前先发 `Shift_L/Shift_R` 的 KeyRelease 重置它。
2. **精确 keycode + shift 层检测**：遍历 keycode 查找目标字符所在层（base/shift），大写字母和符号自动按下/松开 Shift。

## 依赖

```bash
# Debian/Ubuntu
sudo apt install python3-xlib x11-utils
```

## 使用

### 方式一：一键脚本（鸣潮专用）

```bash
python3 krinject_ww.py
```

1. 编辑 `krinject_ww.py` 顶部：
   ```python
   ACCOUNT = "你的手机号"
   PASSWORD = "你的密码"
   ```
2. 启动游戏到登录页，**鼠标点击手机号/账号输入框**
3. 运行脚本：自动找到登录窗口 → 重置 Shift → 3 秒后注入账号 → 提示你点击密码框 → 8 秒后注入密码
4. 检查后**鼠标点击登录**

### 方式二：通用命令行

```bash
# 按窗口标题关键词自动找窗口并注入
python3 krinject.py --find "bilibili游戏 登录_弹框" "13800138000"

# 静默注入（不显示、不进历史，适合密码）
python3 krinject.py --find "bilibili游戏 登录_弹框" -s

# 指定窗口 id 注入
python3 krinject.py 0x4e00029 "hello123"

# 只重置 Shift 状态
python3 krinject.py --find "bilibili游戏 登录_弹框" --reset-shift
```

## 已知限制

- **注入只能追加，不能修改已有内容**：目标输入框里已有字符时，注入会拼接/错乱。请先清空输入框（重新打开登录页最干净）。
- 只支持 base 和 Shift 两层键位（AltGr 层字符会跳过并警告）。
- 只面向 X11/XWayland 窗口；纯 Wayland 原生窗口不支持。
- 请仅用于登录你自己的账号，勿用于任何恶意用途。

## 工作原理速览

```text
XSendEvent (state=0) ──► 老 CEF 登录窗口
     │
     ├─ 先发 Shift_L/Shift_R KeyRelease  → 重置 CEF 内部修饰键状态
     ├─ 数字: keycode 直接按（0→19, 1→10, ..., 9→18）
     └─ 字母/符号: 查 keysym 所在层，shift 层自动加 Shift
```

## License

[MIT](LICENSE)
