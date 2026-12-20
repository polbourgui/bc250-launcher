"""Enregistre une vidéo de démonstration des animations (tests/out/animations.mp4, besoin de ffmpeg).
Horloge virtuelle à 60 images/s : le rendu est fluide même si la machine est lente."""
import os
import time
import subprocess
from harness import load_menu, new_menu, OUT, cleanup

km, home = load_menu()
import pygame
m=new_menu(km)
m.conf["anim"]=True; m.upd={"status":"ok","checked":time.time()-3600}; m.upd_next=1e18
m.conf["sleep_min"]=0
# plus de jeux factices pour remplir la grille
base=[g for g in m.games]
names=["Astro Bot","Gran Turismo 7","Demon's Souls","Returnal","Ratchet & Clank","Spider-Man 2","Horizon","Stellar Blade","Death Stranding 2","Ghost of Yotei","Final Fantasy XVI","Rise of the Ronin","Wolverine","Silent Hill f","Gears","Intergalactic"]
for i in range(len(names)):
    g=km.Game(f"/tmp/fake{i}"); g.title=names[i]
    g.icon_path=base[i%len(base)].icon_path; g.hero_path=base[i%len(base)].hero_path; g.sizes={"jeu":(i+3)*7*2**30,"sauvegardes":0,"captures":0}
    m.games.append(g)
vt=[1000.0]; m.clock=lambda: vt[0]
# précharge
for _ in range(60): m.load_thumbs(10); m.draw()
m.message=""
W,H=m.W,m.H
ff=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","60","-i","-",
    "-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",os.path.join(OUT,"animations.mp4")],stdin=subprocess.PIPE)
def run(sec):
    for _ in range(int(sec*60)):
        vt[0]+=1/60; m.dt=1/60; m.load_thumbs(4); m.draw()
        ff.stdin.write(pygame.image.tostring(m.screen,"RGB"))
def k(b,wait=0.32):
    m.on_button(b); run(wait)
run(0.8)
k("down",0.5); k("right"); k("right"); k("right"); k("right",0.45); k("left"); k("up",0.6)
k("left",0.4); k("down",0.7); k("right",0.4)
for b in ["right","right","right","down","down","down","down","right","up","up","up","up"]: k(b,0.3)
run(0.3); gta=next(g for g in m.games if g.title_id=="PPSA38500"); m.open_game(gta); run(0.8); k("r1",0.5); k("r1",0.5); k("r1",0.6); k("down",0.3)
for b in ["down","down","down","down","up","up"]: k(b,0.25)
k("b",0.7)
k("start",0.6)
for b in ["down","down","down","down","down","down","down"]: k(b,0.22)
k("b",0.8)
k("left",0.3); k("down",0.5); k("down",0.7); k("right",0.3)
for b in ["down"]*8: k(b,0.22)
run(0.3); k("up",0.2); k("up",0.4); k("a",0.9)
for b in ["down","down","up"]: k(b,0.3)
k("b",1.0)
ff.stdin.close(); ff.wait(); cleanup(); print("vidéo ->", os.path.join(OUT, "animations.mp4"))
