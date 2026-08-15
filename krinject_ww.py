#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
krinject_ww - One-shot login injector for Wuthering Waves (bilibili server).

The in-game login dialog is rendered by a legacy CEF webview which cannot
receive keyboard input under XWayland. This script:

  1. finds the login dialog window (title contains "bilibili游戏 登录_弹框")
  2. resets the embedded browser's Shift state
  3. injects the account into the phone/account field
  4. waits a few seconds while you click the password field
  5. injects the password

Usage
-----
  1. Edit ACCOUNT / PASSWORD below.
  2. Start the game until the login dialog appears, click the phone/account
     input field with the mouse.
  3. Run:  python3 krinject_ww.py
  4. When prompted, click the password field (the script waits 8 seconds).
  5. Check both fields, then click login with the mouse.

Note: injection only appends characters; it cannot edit existing content.
Make sure the fields are empty (reload the login page if needed).

License: MIT
"""

import os
import subprocess
import sys
import time

from krinject import Injector, find_window

# ==================== EDIT THESE ====================
ACCOUNT = ""       # phone number (or account)
PASSWORD = ""      # password
# ====================================================

LOGIN_WINDOW_KEYWORD = "bilibili游戏 登录_弹框"
PASSWORD_WAIT = 8      # seconds to wait for you to click the password field


def main():
    if not ACCOUNT or not PASSWORD:
        print("请先修改本脚本顶部的 ACCOUNT 和 PASSWORD！")
        sys.exit(1)

    window_id = find_window(LOGIN_WINDOW_KEYWORD)
    if window_id is None:
        print("未找到登录弹框窗口，请确认游戏登录页已弹出。")
        sys.exit(1)
    print(f"找到登录弹框窗口: {hex(window_id)}")

    inj = Injector(window_id)

    # reset modifier state
    inj.reset_shift()
    print(">>> 3 秒后注入账号（请确保已点击手机号/账号输入框）...")
    time.sleep(3)

    count = inj.type_text(ACCOUNT)
    print(f"账号已注入（{count} 字符）")

    print(f">>> 请现在用鼠标点击【密码输入框】，{PASSWORD_WAIT} 秒后注入密码...")
    time.sleep(PASSWORD_WAIT)

    inj.reset_shift()
    count = inj.type_text(PASSWORD)
    print(f"密码已注入（{count} 字符）")

    print(">>> 全部完成！请检查两个输入框后点击登录。")
    inj.close()


if __name__ == "__main__":
    main()
