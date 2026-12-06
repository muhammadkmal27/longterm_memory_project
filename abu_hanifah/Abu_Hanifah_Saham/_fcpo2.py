from ctypes import *
import time
u=windll.user32
H =0x150f84
u.ShowWindow(H,9); time.sleep(0.5)
u.ShowWindow(H,9); u.ShowWindow(H,9)
for _ in range(3):
    u.SetForegroundWindow(H); time.sleep(0.2)
print('fg=',hex(u.GetForegroundWindow()))
class RECT(Structure):
    _fields_ = [('left',c_long),('top',c_long),('right',c_long),('bottom',c_long)]
r=RECT()
u.GetWindowRect(H,byref(r))
print('rect',r.left,r.top,r.right,r.bottom)
#klik tengah carta
x=r.left+(r.right-r.left)*6//10 
y=r.top+(r.bottom-r.top)*55//100
u.SetCursorPos(x,y); time.sleep(0.2)
u.mouse_event(2,0,0,0,0)  # move
time.sleep(0.1)
u.mouse_event(4,0,0,0,0)  # down
time.sleep(0.08)
u.mouse_event(6,0,0,0,0)  # up
time.sleep(0.6)
print('sadah klik carta')
# Alt + S
u.keybd_event(0x12,0,0,0); time.sleep(0.15)
u.keybd_event(0x53,0,0,0); time.sleep(0.15)
u.keybd_event(0x53,2,0,0); time.sleep(0.15)
u.keybd_event(0x12,2,0,0)
time.sleep(1.2)
print('Alt+S ditekan')
for c in 'FCPO':
    u.keybd_event(ord(c),0,0,0); time.sleep(0.12)
    u.keybd_event(ord(c),2,0,0); time.sleep(0.12)
print('FCPO ditaip')
time.sleep(0.6)
u.keybd_event(0x0D,0,0,0); time.sleep(0.08)
u.keybd_event(0x0D,2,0,0)
print('Enter')
time.sleep(0.5)
print('tajuk=',end='')
