Write-Output "##active_line2##"
import ctypes, time
Write-Output "##active_line3##"
u=ctypes.windll.user32
Write-Output "##active_line4##"
H=0x150f84
Write-Output "##active_line5##"
u.ShowWindow(ctypes.c_void_p(H),9); time.sleep(0.3)
Write-Output "##active_line6##"
u.SetForegroundWindow(ctypes.c_void_p(H)); time.sleep(0.5)
Write-Output "##active_line7##"
def tap(vk):
Write-Output "##active_line8##"
    u.keybd_event(vk,0,0,0); time.sleep(0.05)
Write-Output "##active_line9##"
    u.keybd_event(vk,0,2,0); time.sleep(0.05)
Write-Output "##active_line10##"
u.keybd_event(0x11,0,0,0); time.sleep(0.1)
Write-Output "##active_line11##"
tap(0x31)
Write-Output "##active_line12##"
u.keybd_event(0x11,0,2,0); time.sleep(1.2)
Write-Output "##active_line13##"
b=ctypes.create_unicode_buffer(512)
Write-Output "##active_line14##"
u.GetWindowTextW(ctypes.c_void_p(H),b,512)
Write-Output "##active_line15##"
print('tab1 tajuk=',b.value)
Write-Output "##active_line16##"