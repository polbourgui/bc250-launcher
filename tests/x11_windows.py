"""Fenêtres X11 affichées (nom, position, taille, override-redirect, type), lu avec libX11 par ctypes."""
import ctypes, ctypes.util
X = ctypes.cdll.LoadLibrary(ctypes.util.find_library("X11"))
class WA(ctypes.Structure):
    _fields_ = [("x",ctypes.c_int),("y",ctypes.c_int),("width",ctypes.c_int),("height",ctypes.c_int),
     ("border_width",ctypes.c_int),("depth",ctypes.c_int),("visual",ctypes.c_void_p),("root",ctypes.c_ulong),
     ("class_",ctypes.c_int),("bit_gravity",ctypes.c_int),("win_gravity",ctypes.c_int),("backing_store",ctypes.c_int),
     ("backing_planes",ctypes.c_ulong),("backing_pixel",ctypes.c_ulong),("save_under",ctypes.c_int),
     ("colormap",ctypes.c_ulong),("map_installed",ctypes.c_int),("map_state",ctypes.c_int),
     ("all_event_masks",ctypes.c_long),("your_event_mask",ctypes.c_long),("do_not_propagate_mask",ctypes.c_long),
     ("override_redirect",ctypes.c_int),("screen",ctypes.c_void_p)]
X.XOpenDisplay.restype = ctypes.c_void_p
d = X.XOpenDisplay(None)
X.XDefaultRootWindow.restype = ctypes.c_ulong
root = X.XDefaultRootWindow(ctypes.c_void_p(d))
r, p, ch, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
X.XQueryTree(ctypes.c_void_p(d), ctypes.c_ulong(root), ctypes.byref(r), ctypes.byref(p), ctypes.byref(ch), ctypes.byref(n))
for i in range(n.value):
    w = ch[i]; wa = WA()
    X.XGetWindowAttributes(ctypes.c_void_p(d), ctypes.c_ulong(w), ctypes.byref(wa))
    name = ctypes.c_char_p()
    X.XFetchName(ctypes.c_void_p(d), ctypes.c_ulong(w), ctypes.byref(name))
    X.XInternAtom.restype = ctypes.c_ulong
    X.XGetAtomName.restype = ctypes.c_char_p
    prop = X.XInternAtom(ctypes.c_void_p(d), b"_NET_WM_WINDOW_TYPE", 0)
    at, af, ni, ba = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong()
    data = ctypes.POINTER(ctypes.c_ulong)()
    X.XGetWindowProperty(ctypes.c_void_p(d), ctypes.c_ulong(w), ctypes.c_ulong(prop), 0, 8, 0, 4,
        ctypes.byref(at), ctypes.byref(af), ctypes.byref(ni), ctypes.byref(ba), ctypes.byref(data))
    types = [X.XGetAtomName(ctypes.c_void_p(d), ctypes.c_ulong(data[k])) for k in range(ni.value)]
    if wa.map_state == 2:
        print("type=", types)
        print(name.value, wa.x, wa.y, wa.width, wa.height, "override_redirect=", wa.override_redirect)
