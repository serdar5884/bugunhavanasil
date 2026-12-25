import cv2, sys, glob, numpy as np, os
os.makedirs("out", exist_ok=True); r = np.random.default_rng(1)
for p in sorted(glob.glob("ham/*.png")):   # 16 bit (poz -2) -> 8 bit JPEG, taramalı (bantlanma olmasın)
    a = cv2.imread(p, -1)[..., :3].astype(np.float32) / 65535; l = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4) * 4
    y = np.sqrt(np.clip(l / 4, 0, 1)) * 255 + r.random(l.shape, np.float32) - .5   # sqrt kodlama
    cv2.imwrite("out/" + os.path.basename(p)[:-4] + ".jpg", np.clip(y, 0, 255).round().astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, 0x111111])
