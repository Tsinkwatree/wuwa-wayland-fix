# krinject

> Inject keyboard events into X11 windows, fixing legacy **CEF (Chromium Embedded Framework) login pages that cannot receive keyboard input under Linux/Wayland/XWayland**.
>
> Written for the **Wuthering Waves (wuwa) bilibili server** legacy login page; also works for other similar legacy CEF login windows.
>
> [中文 README](README.md)

---

## Background

The Wuthering Waves (wuwa) bilibili-server login page is rendered by a **legacy CEF embedded browser**. It works fine on Windows, but on Linux (Wayland compositor + XWayland) this login window declares `Client accepts input or input focus: False`, which means:

- The window manager never gives it the X keyboard focus
- `_NET_ACTIVE_WINDOW` stays 0, so Wine/Proton also think there is no active window
- **All keyboard input is dropped**: real keys, XTEST (xdotool), wtype — nothing works

> Note: bilibili did ship a new-tech login page at some point, and wuwa briefly used it once — then reverted to the old one. So Linux players are still stuck with this problem today.

## How it works

`XSendEvent` sends synthetic `KeyPress/KeyRelease` events **directly to the login window**, bypassing X focus routing (the only channel that reaches legacy CEF). Additionally:

1. **Reset Shift state**: legacy CEF maintains its own modifier state internally and ignores the `state` field of synthetic events. If Shift gets "stuck", digits become symbols (`1->!`, `3->#`, `0->)`). We send `Shift_L/Shift_R` KeyRelease events first to reset it.
2. **Exact keycode + shift-layer detection**: scans keycodes to find which layer (base/shift) a character lives on; uppercase letters and symbols automatically press/release Shift.

## Requirements

```bash
# Debian/Ubuntu
sudo apt install python3-xlib x11-utils
```

## Usage

### One-shot script (wuwa-specific)

```bash
python3 krinject_ww.py
```

1. Edit the top of `krinject_ww.py`:
   ```python
   ACCOUNT = "your phone number"
   PASSWORD = "your password"
   ```
2. Start the game until the login dialog appears, **click the phone/account field with the mouse**
3. Run the script: it finds the login window -> resets Shift -> injects the account after 3 s -> prompts you to click the password field -> injects the password after 8 s
4. Check both fields, then **click login with the mouse**

### Generic CLI

```bash
# auto-find window by title keyword and inject
python3 krinject.py --find "bilibili游戏 登录_弹框" "13800138000"

# silent mode (no echo, not stored in history; good for passwords)
python3 krinject.py --find "bilibili游戏 登录_弹框" -s

# inject into a specific window id
python3 krinject.py 0x4e00029 "hello123"

# only reset the Shift state
python3 krinject.py --find "bilibili游戏 登录_弹框" --reset-shift
```

## Known limitations

- **Injection only appends; it cannot edit existing content.** If the target field already has characters, the injected text will be appended or garbled. Clear the field first (reopening the login page is the cleanest way).
- Only base and Shift layers are supported (AltGr-layer characters are skipped with a warning).
- X11/XWayland windows only; pure Wayland-native windows are not supported.
- Use it only to log into your own accounts, never for malicious purposes.

## How it works (quick view)

```text
XSendEvent (state=0) ──► legacy CEF login window
     │
     ├─ send Shift_L/Shift_R KeyRelease first → reset CEF's modifier state
     ├─ digits: press keycode directly (0->19, 1->10, ..., 9->18)
     └─ letters/symbols: find keysym layer; auto press Shift for shift layer
```

## License

[MIT](LICENSE)
