import ctypes, time, sys
u=ctypes.windll.user32
u.EnumWindows.argtypes=[ctypes.c_void_p,ctypes.c_void_p]
u.GetWindowTextLengthW.restype=ctypes.c_int
u.GetWindowTextW.argtypes=[ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_int]
u.GetForegroundWindow.restype=ctypes.c_void_p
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
tg=[(h,t) for h,t in wins if 'tradingview' in t.lower()]
if not tg: print('TIADA TV'); sys.exit()
h,t=tg[-1]
print('TARGET:',hex(h),t)
print('FOREGROUND:',hex(u.GetForegroundWindow()))
