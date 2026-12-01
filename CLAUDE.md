# Installing Lumen for a user (instructions for coding agents)

Goal: get Lumen running on the user's Windows PC with a desktop shortcut. The user should not have to code.

1. **Check the platform**: Windows 10/11 64-bit with a Bluetooth adapter (`Get-PnpDevice -Class Bluetooth`). Lumen is Windows-only.
2. **Install**:
   - Preferred: download `Lumen-Setup.exe` from the latest GitHub release of this repository (`gh release download --pattern Lumen-Setup.exe`) and run it. Tell the user to accept the Windows SmartScreen prompt (More info → Run anyway) and the admin prompt for the firewall rule.
   - If there is no release yet: install Python 3.12 (`winget install Python.Python.3.12`), then run `.\build.ps1` from the repo root (it installs dependencies and Inno Setup, and produces `dist\Lumen-Setup.exe`), then run that installer.
3. **Before the first launch**, remind the user to close the duoCo StripX / ELK-BLEDOM phone app: the controller accepts only one Bluetooth connection.
4. **Verify**: launch Lumen; the status pill at the top should turn green ("Connected · MELK-…"). If it keeps searching, run `python tools\scan.py` to confirm the controller is advertising, and ask the user to unplug and replug the controller's USB power.
5. **First settings** (Lumen → Settings):
   - *Number of LEDs*: the strip's LED count (box label, or about 30–60 per metre) so multicolor animations span the whole strip.
   - *Color order*: change it if red shows up as green, etc.
   - *3D preview*: mirror the room / flip the strip direction to match the desk.
6. **Two PCs on one strip**: install Lumen on both, keep them on the same local network, and keep "Start with Windows" enabled so the strip turns off only when the last PC goes away.

Never ask the user to edit code. Never commit personal data (addresses, MAC addresses, emails) to this repository.
