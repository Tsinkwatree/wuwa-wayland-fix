#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
krinject - X11 keyboard injector for legacy CEF/embedded webviews that cannot
receive keyboard input under XWayland.

Background
----------
Some games / launchers (e.g. Wuthering Waves bilibili server) render their login
page with an old CEF (Chromium Embedded Framework) window. On Linux under a
Wayland compositor + XWayland, this window declares
``Client accepts input or input focus: False`` in its WM_HINTS, so:

  * the window manager never gives it the X keyboard focus
  * ``_NET_ACTIVE_WINDOW`` stays 0x0, so Wine/Proton also thinks there is no
    active window
  * as a result ALL keyboard input is dropped: real keys, XTEST (xdotool),
    wtype, etc.

However, synthetic events sent with ``XSendEvent`` directly to the window
*do* reach the embedded browser. This tool exploits that path.

The embedded browser also maintains its own modifier state internally and
ignores the ``state`` field of synthetic events. If Shift gets "stuck", digits
come out as symbols (1->!, 3->#, 0->)). We therefore send Shift_L/Shift_R
KeyRelease events first to reset that state.

Note: the injected text is appended to whatever is already in the input field.
The legacy CEF cannot be reliably modified / overwritten by injection, so make
sure the target input field is empty first (or reload the login page).

Requires
--------
  * python3-xlib
  * x11-utils (xwininfo)

Usage
-----
  krinject.py <window-id> <text>        # inject plain text
  krinject.py <window-id> -s            # silent mode (read from stdin, no echo)
  krinject.py --find <keyword> <text>   # auto-find window by title keyword
  krinject.py --find <keyword> -s

License: MIT
"""

import argparse
import getpass
import os
import subprocess
import sys
import time

from Xlib import display, X
from Xlib.protocol import event

DEFAULT_DELAY = 0.06      # seconds between key events
SHIFT_L_KEYCODE = 50
SHIFT_R_KEYCODE = 62


# --------------------------------------------------------------------------- #
# window discovery
# --------------------------------------------------------------------------- #
def find_window(keyword, display_name=":0"):
    """Return the first window id whose title contains `keyword`.

    Use with something like: find_window("bilibili游戏 登录_弹框")
    """
    env = dict(os.environ)
    env["DISPLAY"] = display_name
    try:
        out = subprocess.check_output(
            ["xwininfo", "-root", "-tree"], text=True, env=env,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        print("错误: 未找到 xwininfo，请安装 x11-utils", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"错误: 无法查询 X 窗口树: {exc}", file=sys.stderr)
        sys.exit(1)
    for line in out.splitlines():
        if keyword in line:
            return int(line.split()[0], 16)
    return None


# --------------------------------------------------------------------------- #
# key sequence mapping
# --------------------------------------------------------------------------- #
def text_to_keyseq(text, d):
    """Convert text into a list of (keycode, level) tuples.

    level 0 = press the key directly
    level 1 = press with Shift_L held
    Characters on higher layers (AltGr) are reported and skipped.
    """
    seq = []
    for ch in text:
        keysym = ord(ch)
        found = None
        for kc in range(8, 256):  # valid X keycodes
            try:
                syms = d.get_keyboard_mapping(kc, 1)[0]
            except Exception:
                continue
            for level in range(2):  # base and shift layers
                if level < len(syms) and syms[level] == keysym:
                    found = (kc, level)
                    break
            if found:
                break
        if found is None:
            print(f"警告: 找不到字符 {ch!r} 的键位（可能是不支持的符号），已跳过")
            continue
        seq.append(found)
    return seq


# --------------------------------------------------------------------------- #
# event sending
# --------------------------------------------------------------------------- #
class Injector:
    """Sends synthetic X11 keyboard events to a target window."""

    def __init__(self, window_id, display_name=":0", delay=DEFAULT_DELAY):
        self.d = display.Display(display_name)
        self.win = self.d.create_resource_object("window", window_id)
        self.root = self.d.screen().root
        self.delay = delay

    # -- low level ----------------------------------------------------------
    def _send(self, keycode, is_press):
        ev_type = event.KeyPress if is_press else event.KeyRelease
        ev = ev_type(
            detail=keycode,
            time=X.CurrentTime,
            root=self.root,
            window=self.win,
            child=0,
            root_x=0,
            root_y=0,
            event_x=0,
            event_y=0,
            state=0,
            same_screen=1,
        )
        self.win.send_event(ev, event_mask=0)
        self.d.flush()

    # -- public actions -----------------------------------------------------
    def reset_shift(self):
        """Send Shift KeyRelease events to reset the browser's modifier state."""
        self._send(SHIFT_L_KEYCODE, False)
        self._send(SHIFT_R_KEYCODE, False)
        self.d.flush()

    def type_text(self, text):
        """Inject text. Returns the number of successfully mapped characters."""
        seq = text_to_keyseq(text, self.d)
        for keycode, level in seq:
            shift = level == 1
            if shift:
                self._send(SHIFT_L_KEYCODE, True)
                time.sleep(self.delay)
            self._send(keycode, True)
            time.sleep(self.delay)
            self._send(keycode, False)
            time.sleep(self.delay)
            if shift:
                self._send(SHIFT_L_KEYCODE, False)
                time.sleep(self.delay)
        return len(seq)

    def close(self):
        self.d.close()


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main():
    parser = argparse.ArgumentParser(
        description="向 X11 窗口注入键盘事件（用于老 CEF 登录页收不到键盘的问题）"
    )
    parser.add_argument("window", nargs="?", help="目标窗口 id（十六进制，如 0x4e00029）")
    parser.add_argument("text", nargs="?", help="要注入的文本；或 -s 从 stdin 静默读取")
    parser.add_argument("--find", metavar="关键词", help="按窗口标题关键词自动查找窗口")
    parser.add_argument("--reset-shift", action="store_true", help="只重置 Shift 状态，不注入")
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY, help="每键间隔秒")
    args = parser.parse_args()

    window_id = None
    if args.find:
        window_id = find_window(args.find)
        if window_id is None:
            print(f"错误: 未找到标题包含 '{args.find}' 的窗口")
            sys.exit(1)
        print(f"找到窗口: {hex(window_id)}")
    elif args.window:
        window_id = int(args.window, 16)
    else:
        parser.print_help()
        sys.exit(1)

    inj = Injector(window_id, delay=args.delay)

    if args.reset_shift:
        inj.reset_shift()
        print("Shift 状态已重置")
        inj.close()
        return

    if args.text is None:
        parser.print_help()
        sys.exit(1)

    if args.text == "-s":
        text = getpass.getpass("输入要注入的文本（静默，无回显）: ")
        if not text:
            print("空输入，取消")
            inj.close()
            sys.exit(0)
    else:
        text = args.text

    inj.reset_shift()
    count = inj.type_text(text)
    inj.close()
    print(f"注入完成: {count} 个字符 -> {hex(window_id)}")


if __name__ == "__main__":
    main()
