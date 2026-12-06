import ctypes, ctypes.wintypes as wt, subprocess, time

user32 = ctypes.windll.user32

ps = "Get-Process | Where-Object { $_.ProcessName -like '*WhatsApp*' } | ForEach-Object { $_.Id }"
out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
pids = set(int(x) for x in out.stdout.split() if x.strip().isdigit())
print("PIDs:", pids)

EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
found = []

def cb(hwnd, lparam):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value in pids:
        n = user32.GetWindowTextLengthW(hwnd)
        b = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, b, n + 1)
        c = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, c, 256)
        found.append({"hwnd": hwnd, "title": b.value, "class": c.value,
                      "visible": bool(user32.IsWindowVisible(hwnd)),
                      "iconic": bool(user32.IsIconic(hwnd))})
    return True

user32.EnumWindows(EnumWindowsProc(cb), 0)
for f in found:
    print(f)

if found:
    best = next((f for f in found if f["title"]), None) or \
           next((f for f in found if f["visible"]), None) or found[0]
    print("BEST:", best)
    h = best["hwnd"]
    if best["iconic"]:
        user32.ShowWindow(h, 9)
    user32.ShowWindow(h, 5)
    user32.BringWindowToTop(h)
    user32.SetForegroundWindow(h)
    time.sleep(0.5)
    nf = user32.GetForegroundWindow()
    lb = user32.GetWindowTextLengthW(nf)
    bb = ctypes.create_unicode_buffer(lb + 1)
    user32.GetWindowTextW(nf, bb, lb + 1)
    print("FOREGROUND NOW:", repr(bb.value))
else:
    print("TIADA_TETINGKAP")
