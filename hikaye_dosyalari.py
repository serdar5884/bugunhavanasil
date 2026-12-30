#!/usr/bin/env python3
"""
Sadece hikâye olarak paylaşmak isteyen ortak sayfalar için (hikaye_ortaklar.json):
günün il videosu ve görseli 'hikaye' dalına sabit adlarla konur. Adresler her gün aynıdır:
  https://raw.githubusercontent.com/serdar5884/bugunhavanasil/hikaye/<İl>_hikaye.mp4
  https://raw.githubusercontent.com/serdar5884/bugunhavanasil/hikaye/<İl>_hikaye.jpg
"""
import json, os, shutil, subprocess, tempfile
from il_ozel import HIKAYE_AYRI  # ortak Reels'inden ayrı hikâye tasarımı olan sayfalar

iller = json.load(open("hikaye_ortaklar.json", encoding="utf-8"))
tmp = tempfile.mkdtemp()
var = []
for il in iller:
    son = f"yayin/il_ozel/{il}/son.txt"
    if not os.path.exists(son):
        continue
    ort = json.load(open("ortaklar.json", encoding="utf-8")).get(il, []) if os.path.exists("ortaklar.json") else []
    lst = f"yayin/il_ozel/{il}/liste.txt"
    varyant = open(lst).read().split() if os.path.exists(lst) else [open(son).read().strip()]
    ekler = [x for x in iller[il] if x not in ort or x in HIKAYE_AYRI]
    jpg = open(son).read().strip()
    if ekler and len(varyant) > len(ort):  # bir ortak sayfanın takip çağrısını taşımayan ek video
        jpg = varyant[len(ort)]
    mp4, kapak = jpg[:-4] + ".mp4", jpg[:-4] + "_kapak.jpg"
    if os.path.exists(mp4):
        shutil.copy(mp4, os.path.join(tmp, f"{il}_hikaye.mp4")); var.append(f"{il}_hikaye.mp4")
    if os.path.exists(kapak):
        shutil.copy(kapak, os.path.join(tmp, f"{il}_hikaye.jpg")); var.append(f"{il}_hikaye.jpg")
    # sayfaya özel tasarım: <sayfa>_hikaye.mp4/jpg (sırası: ortaklar.json'daki yeri ya da onlardan sonra gelen ek varyant)
    for sayfa in iller[il]:
        i = len(ort) + ekler.index(sayfa) if sayfa in ekler else ort.index(sayfa)
        if i >= len(varyant):
            continue
        g = varyant[i]
        for kaynak, ad in ((g[:-4] + ".mp4", f"{sayfa}_hikaye.mp4"), (g[:-4] + "_kapak.jpg", f"{sayfa}_hikaye.jpg")):
            if os.path.exists(kaynak):
                shutil.copy(kaynak, os.path.join(tmp, ad)); var.append(ad)
if not var:
    raise SystemExit("Hikâye dosyası yok")
git_dir = os.path.abspath(subprocess.check_output(["git", "rev-parse", "--git-dir"], text=True).strip())
env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"), GIT_DIR=git_dir, GIT_WORK_TREE=tmp)
subprocess.run(["git", "add", "-f", *var], env=env, cwd=tmp, check=True)
agac = subprocess.check_output(["git", "write-tree"], env=env, cwd=tmp, text=True).strip()
c = subprocess.check_output(["git", "-c", "user.name=hava-bot", "-c", "user.email=hava-bot@users.noreply.github.com",
                             "commit-tree", agac, "-m", "hikaye"], text=True).strip()
subprocess.run(["git", "push", "-q", "-f", "origin", f"{c}:refs/heads/hikaye"], check=True)
print("Hikâye dosyaları güncellendi:", ", ".join(var))
