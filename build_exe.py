"""Build a standalone DesktopPetCat.exe (no Python needed to run it).

    pip install pyinstaller pillow
    python build_exe.py

The app ends up in dist/DesktopPetCat.exe.
"""
import os
import subprocess
import sys

from PIL import Image

import sprites

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

# app icon: the cat's happy face, cropped square
img, (hx, hy) = sprites.render(eyes='happy', mouth='smile', blush=True)
half = 19 * sprites.SCALE
icon = img.crop((hx - half, hy - half - 4 * sprites.SCALE, hx + half, hy + half - 4 * sprites.SCALE))
icon = icon.resize((256, 256), Image.Resampling.NEAREST)
icon.save('cat.ico', sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

subprocess.check_call([
    sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--windowed',
    '--name', 'DesktopPetCat', '--icon', 'cat.ico', 'cat_app.py',
])
print('\nDone: dist/DesktopPetCat.exe')
