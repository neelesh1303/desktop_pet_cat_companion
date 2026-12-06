# Desktop Pet Cat

A lightweight, very affectionate desktop pet written in Python with Tkinter.

A chibi pixel-art black cat (big sparkly eyes, pink ears, rosy cheeks) lives on top of your taskbar in a transparent, borderless, always-on-top window. It wanders around, has moods, and reacts to almost everything you do.

## How to play

| Do this | And the cat... |
|---|---|
| Wiggle the cursor over it | gets petted: purrs, shuts its eyes happily, floats hearts, and after a while gets heart-eyes |
| Keep rubbing its belly | ...might be a trap. Watch out for the swat |
| Click it | talks to you (and meows) |
| Click its nose | **boop!** |
| Double-click it | does a happy hop |
| **Triple-click it** | waves goodbye and closes |
| Drag it | picks it up. It dangles, then gets grumpy if you hold it too long. Let go while moving to throw it |
| Move the cursor fast near it | sets off its hunting instinct: it crouches, wiggles, and pounces at your cursor |
| Right-click it | opens the menu: fish treat, yarn ball, "come here", nap time, sound on/off, rename, goodbye |

**Toys:** the **yarn ball** rolls and bounces. You can drag and throw it, the cat chases and swats it, and right-clicking it puts it away. A **fish treat** drops in, and the cat runs over and eats it bite by bite.

**On its own** the cat wanders, grooms, yawns, bleps, looks around, chirps at you, and naps when you leave it alone (Zzz). You can pet it while it sleeps, and clicking wakes it up. It gets hungry over time and will beg for a snack. Affection, hunger, name and sound settings are saved in `%APPDATA%\DesktopPetCat\save.json`, so it remembers you (and greets you when you come back).

## Running

**Without Python:** download `DesktopPetCat.exe` from the [Releases](https://github.com/neelesh1303/desktop_pet_cat_companion/releases) page (if available) and double-click it. Triple-click the cat to close it.

**From source:**

```
pip install pillow
pythonw cat_app.py
```

`pythonw` runs it with no console window, so it works well from a desktop shortcut.

**Build the .exe yourself:**

```
pip install pyinstaller pillow
python build_exe.py
```

The app is written to `dist/DesktopPetCat.exe`.

## Files

- `cat_app.py`: the app (window, behaviour state machine, interactions, toys)
- `sprites.py`: draws every pose and expression procedurally as pixel art. Run `python sprites.py` to write a contact sheet of the poses
- `build_exe.py`: packages everything into a single `DesktopPetCat.exe` with a cat icon
- `sounds.py`: synthesizes the meows, purr and crunch at runtime (Windows `winsound`), so there are no audio files

The `idle_*.png` / `pet_*.png` files and `generate_assets*.py` scripts are from the earlier version and are no longer used.
