import ctypes, sys, time
u=ctypes.windll.user32
u.EnumWindows.argtypes=[ctypes.c_void_p,ctypes.c_void_p]
u.GetWindowTextLengthW.restype=ctypes.c_int
u.GetWindowTextW.argtypes=[ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_int]
u.ShowWindow.argtypes=[ctypes.c_void_p,ctypes.c_int]
u.SetForegroundWindow.argtypes=[ctypes.c_void_p]
u.IsZoomed.argtypes=[ctypes.c_void_p]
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
for h,t in wins: print(hex(h),'|',t)
print('---')
k=['tradingview','klse','screener','sign in','log in','chart','login']
tg=[(h,t) for h,t in wins if any(x1 in t.lower() for x1 in k)]
if not tg: print('TIADA tetingkap TradingView')
for h,t in tg:
    print('sebelum zoomed:', u.IsZoomed(h))
    u.ShowWindow(h,3)
    u.SetForegroundWindow(h)
    time.sleep(0.4)
    print('DIBESARKAN:',t,'| zoomed:', u.IsZoomed(h))
