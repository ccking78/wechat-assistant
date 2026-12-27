"""Isolated Windows UIA capability probe; emits no account names or chat text.

Only process paths, version numbers, control types and automation IDs are examined.
The process never launches, focuses, clicks, types, scrolls or changes settings.
"""

import json
import sys


def probe():
    try:
        import win32api
        import win32con
        import win32gui
        import win32process
        import win32ts
        from pywinauto import Desktop
    except ImportError:
        return {"status": "dependency_missing", "message": "缺少 Windows 检查依赖，请重新运行安装脚本。"}

    # A locked/disconnected desktop must not be inspected. Never activate a window.
    session = win32ts.ProcessIdToSessionId(win32api.GetCurrentProcessId())
    if win32ts.WTSQuerySessionInformation(None, session, win32ts.WTSConnectState) != win32ts.WTSActive:
        return {"status": "locked", "message": "当前 Windows 会话未连接，请返回本机交互桌面后检查。"}
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user32.OpenInputDesktop.restype = wintypes.HANDLE
    user32.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    user32.CloseDesktop.argtypes = [wintypes.HANDLE]
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                  wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    desktop = user32.OpenInputDesktop(0, False, 0x0001)  # DESKTOP_READOBJECTS
    if not desktop:
        return {"status": "locked", "message": "桌面已锁定或不可访问，请解锁后再检查。"}
    try:
        name, needed = ctypes.create_unicode_buffer(256), wintypes.DWORD()
        if not user32.GetUserObjectInformationW(desktop, 2, name, ctypes.sizeof(name), ctypes.byref(needed)) or name.value != "Default":
            return {"status": "locked", "message": "桌面已锁定或不可访问，请解锁后再检查。"}
    finally:
        user32.CloseDesktop(desktop)

    windows = []

    def visit(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        handle = None
        try:
            handle = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            buffer, size = ctypes.create_unicode_buffer(32768), wintypes.DWORD(32768)
            if not kernel32.QueryFullProcessImageNameW(int(handle), 0, buffer, ctypes.byref(size)):
                return
            path = buffer.value
            if path.lower().endswith("\\weixin.exe") and win32gui.GetWindowText(hwnd) in {"微信", "Weixin", "WeChat"}:
                windows.append((hwnd, path))
        except Exception:
            pass
        finally:
            if handle:
                handle.Close()

    win32gui.EnumWindows(visit, None)
    if not windows:
        return {"status": "not_running", "message": "没有发现可检查的微信主窗口。请打开微信，完成登录后再检查。"}
    if len(windows) != 1:
        return {"status": "ambiguous", "message": "发现多个微信窗口，无法唯一确认主窗口；请保留一个主窗口后再检查。"}
    hwnd, path = windows[0]
    info = win32api.GetFileVersionInfo(path, "\\")
    ms, ls = info["FileVersionMS"], info["FileVersionLS"]
    version = f"{ms >> 16}.{ms & 0xffff}.{ls >> 16}.{ls & 0xffff}"
    root = Desktop(backend="uia").window(handle=hwnd).wrapper_object()
    # No Name/Value properties are read. The selectors use only control types/IDs.
    controls = root.descendants()
    types = {control.element_info.control_type for control in controls}
    ids = {control.element_info.automation_id for control in controls}
    base = {"version": version, "control_count": len(controls)}
    if "login_layout_" in ids:
        return {**base, "status": "login_required", "message": "微信停在登录页，请你自行完成登录后再检查。"}
    if "Edit" not in types or "List" not in types:
        return {**base, "status": "uia_unavailable", "message": "微信未暴露搜索框与消息列表控件，当前账号无法使用 pyweixin 读取。微信读取已暂停。"}
    return {**base, "status": "controls_detected", "message": "检测到编辑框和列表控件，仍须核验指定会话与消息准确性；读取继续保持暂停。"}


if __name__ == "__main__":
    try:
        data = probe()
    except Exception:
        data = {"status": "check_failed", "message": "检查未完成；没有读取消息，请稍后重试。"}
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(data, ensure_ascii=False))
