# Valorant Auto-Mute

Mutes (or lowers) VALORANT's audio when you leave the game window with Alt+Tab
or minimize it, and gives the original volume back when you return.

Program Preview

<img width="342" height="462" alt="image" src="https://github.com/user-attachments/assets/deacf64e-9b55-4d0c-a9ad-5437a61efa96" />

## How it works

- Uses only the Windows audio session API, the same controls as the Windows
  Volume Mixer.
- No injection, no reading of game memory, no changes to game files.
- The game's original volume is saved to `%APPDATA%\ValorantAutoMute.json`
  before it is changed, so it is restored even if the game or this program
  closes while the audio is lowered.

## Run from source

```
pip install -r requirements.txt
python valorant_automute.py
```

## Build the .exe

```
build.bat
```

The result is `dist\ValorantAutoMute\ValorantAutoMute.exe`. Share the whole
`dist\ValorantAutoMute` folder as a zip, not the .exe alone.

Requirements: Python 3 and the
[Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
with "Desktop development with C++". To build with a different Python, run
`set PYTHON=py -3.12` first.

### Why build with Nuitka and not PyInstaller --onefile

A PyInstaller `--onefile` exe often gets flagged on VirusTotal (false
positive) because:

- its prebuilt bootloader is shared by many Python malware samples;
- it unpacks itself to `%TEMP%` and runs from there, as droppers do;
- UPX packing, which PyInstaller uses when UPX is installed, looks like hiding;
- the program watches the foreground window and changes another process's
  audio, which heuristic engines score as suspicious when combined with the
  points above.

`build.bat` therefore compiles to real C code with Nuitka, builds a folder
(`--standalone`) instead of a self-extracting exe, uses no UPX, and writes
version info (product, company, version) into the exe.

A brand-new unsigned exe can still get a few generic or machine-learning
detections. To reduce them further:

- sign the exe with a code-signing certificate;
- report false positives to the vendors that flag it, for example Microsoft:
  https://www.microsoft.com/wdsi/filesubmission
