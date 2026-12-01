# Lumen

Lumen controls a Bluetooth LED strip from your Windows PC, and works with **two PCs sharing one desk and one strip**. A live 3D model of the desk shows what the strip is doing.

![Color](docs/color.jpg)

## Install

1. Download **`Lumen-Setup.exe`** from **Releases**.
2. Open it. If Windows shows "Windows protected your PC", click **More info → Run anyway** (the app is not code-signed).
3. Accept the network permission prompt (it lets the two PCs see each other).

Lumen finds the strip on its own. Close the **duoCo StripX** phone app first: only one device can control the strip at a time.

> Using Claude Code? Just ask it: *"Install Lumen from this repository"*. The steps it should follow are in [CLAUDE.md](CLAUDE.md).

## Use

The **power button** (or the Space bar) and **brightness** are always at the top, over the 3D preview.

**Color** — tap the wheel, grab a color anywhere on screen with the eyedropper, or pick a white (warm → cool). **+** saves a color to *My colors*.

**Animations** — 270+ of them:
- **Multicolor**: the strip's built-in animations, with several colors side by side that move along the strip (waves, tails, running dots, Fire, Ocean, Christmas…). They keep running even when the PC is off.
- **Single color**: animations played by the PC; the whole strip changes color together (northern lights, storm, candle…).
- **My creations**: **Create** → pick a motion, up to 6 colors, speed and strength. The strip shows the result while you edit.

Tap the star to add an animation to **Favorites**. The slider at the bottom sets the speed.

![Animations](docs/animations.jpg)

**Sync** — **Screen**: the strip takes the colors of your screen (movies, games). **Music**: it pulses to your PC's sound.

![Sync](docs/sync.jpg)

**Schedules** — turn off in 15 min / 30 min / 1 h…, daily schedules (e.g. a sunrise wake-up at 7:00 on weekdays) and automatic off.

![Schedules](docs/schedules.jpg)

### Two PCs, one strip
- The strip turns off when you shut down, sleep or lock your PC (**Windows + L**), and comes back when you return — **unless the other PC is still on**, in which case the strip stays on and the other PC takes over.
- If the other PC is already controlling the strip, Lumen asks whether you want to **take control**. The other PC is told who took it and can take it back.
- **Settings → 3D preview** lets you mirror the room and flip the strip direction to match your own desk.

### Next to the clock
Closing the window keeps Lumen running next to the clock: right-click its icon to turn the strip on/off, start Ambilight, music sync or a timer.

## Requirements

- Windows 10 or 11 (64-bit) with Bluetooth
- An LED strip with a Bluetooth controller from the **MELK / ELK-BLEDOM / duoCo StripX** family (tested with `MELK-OA21`, an addressable RGBIC strip)
- For two PCs: both on the same local network

## Technical overview

```
 ┌──────────────────── Windows PC ─────────────────────┐
 │  UI: HTML + three.js (WebView2 via pywebview)        │
 │        │                                             │
 │  Python core: animations, Ambilight (screen capture),│
 │  music (system audio), schedules, power events       │
 │        ├── Bluetooth LE (bleak) ─────────────────────┼──► MELK controller ──► LED strip
 │        │     service FFF0, write FFF3, 7E … EF frames│
 │        └── UDP 48653 on the local network ◄──────────┼──► other PC running Lumen
 └──────────────────────────────────────────────────────┘
```

| Command | Frame |
|---|---|
| Handshake (MELK) | `7E 07 83`, then `7E 04 04` |
| Power on / off | `7E 00 04 F0 00 01 FF 00 EF` / `7E 00 04 00 00 00 FF 00 EF` |
| Color | `7E 00 05 03 RR GG BB 00 EF` |
| Brightness (0-100) | `7E 04 01 LL FF 00 FF 00 EF` |
| Multicolor mode (0-212) | `7E 05 03 MM 06 FF FF 00 EF` |
| Scene (1-28) | `7E 05 31 SS 07 FF FF 01 EF` |
| Speed (0-100) | `7E 04 02 VV FF FF FF 00 EF` |
| Number of LEDs | `7E 07 21 LO HI 00 FF 00 EF` |
| Color order | `7E 06 81 R G B FF 00 EF` |

**Develop:** `pip install -r requirements.txt`, then `python app\main.py`.
**Build the installer:** `.\build.ps1` → `dist\Lumen-Setup.exe`.
**Release:** `git tag v1.2.0` then `git push --tags` — GitHub Actions builds the installer and attaches it to the release.
**Diagnostics:** `tools\scan.py` lists nearby BLE devices, `tools\send.py` sends raw frames.

## License

MIT — see [LICENSE](LICENSE). Bundles [three.js](https://threejs.org) (MIT). Not affiliated with duoCo or the controller manufacturers.
