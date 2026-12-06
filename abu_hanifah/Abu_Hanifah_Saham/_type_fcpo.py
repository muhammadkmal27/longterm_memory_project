import ctypes, time
u=ctypes.windll.user32
u.EnumWindows.argtypes=[ctypes.c_void_p,ctypes.c_void_p]
u.GetWindowTextLengthW.restype=ctypes.c_int
u.GetWindowTextW.argtypes=[ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_int]
u.GetForegroundWindow.restype=ctypes.c_void_p
u.SetForegroundWindow.argtypes=[ctypes.c_void_p]
u.ShowWindow.argtypes=[ctypes.c_void_p,ctypes.c_int]
u.IsZoomed.argtypes=[ctypes.c_void_p]
u.keybd_event.argtypes=[ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int]
P=ctypes.WINFUNCTYPE(ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p)
def ttl(h):
    n=u.GetWindowTextLengthW(h)
    if n==0: return ''
    b=ctypes.create_unicode_buffer(n+1)
    u.GetWindowTextW(h,b,n+1)
    return b.value
wins=[]
def cb(h,l):
    if u.IsWindowVisible(h):
        t=ttl(h)
        if t: wins.append((h,t))
    return 1
u.EnumWindows(P(cb), None)
tg=[(h,t) for h,t in wins if 'tradingview' in t.lower()]
if not tg:
    print('TIADA TV')
    raise SystemExit(1)
h,t=tg[-1]
print('TARGET=',hex(h),t)
u.ShowWindow(h,3)
u.SetForegroundWindow(h)
time.sleep(0.6)
print('foreground=',hex(u.GetForegroundWindow()),'zoomed=',u.IsZoomed(h))
def tap(vk):
    u.keybd_event(vk,0,0,0)
    time.sleep(0.06)
print('=== buka menu simbol ===')
tap(0x2B)
time.sleep(1.0)
for c in 'FCPO':
    tap(ord(c))
time.sleep(0.8)
print('selesai taip FCPO')
tap(0x0D)
print('Enter ditekan')
time.sleep(0.5)
print('tajuk=',ttl(h))
