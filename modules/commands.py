import os
import subprocess
import webbrowser
from pathlib import Path
from . import multimedia

# Percorsi relativi alle cartelle di Windows, risolti solo al caricamento.
LOCATIONS = {
    "steam": [r"%ProgramFiles(x86)%\Steam\steam.exe"],
    "epic": [r"%ProgramFiles(x86)%\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe"],
    "amazon": [r"%LocalAppData%\Amazon Games\App\Amazon Games.exe"],
    "cyberpunk": [r"%ProgramFiles(x86)%\Steam\steamapps\common\Cyberpunk 2077\bin\x64\Cyberpunk2077.exe"],
    "discord": [r"%LocalAppData%\Discord\app-*\Discord.exe"],
    "nvidia": [r"%ProgramFiles%\NVIDIA Corporation\NVIDIA app\CEF\NVIDIA app.exe"],
    "code": [r"%LocalAppData%\Programs\Microsoft VS Code\Code.exe", r"%ProgramFiles%\Microsoft VS Code\Code.exe"],
    "dbeaver": [r"%ProgramFiles%\DBeaver\dbeaver.exe", r"%LocalAppData%\DBeaver\dbeaver.exe"],
    "codex": [r"%APPDATA%\npm\node_modules\@openai\codex\node_modules\@openai\codex-win32-x64\vendor\x86_64-pc-windows-msvc\bin\codex.exe"],
    "spotify": [r"%APPDATA%\Spotify\Spotify.exe"],
}


def registry_paths(name):
    if os.name != "nt":
        return
    import winreg
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                key = r"Software\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + name
                with winreg.OpenKey(root, key, 0, winreg.KEY_READ | view) as handle:
                    yield winreg.QueryValue(handle, "").strip('"')
            except OSError:
                pass
    if name.lower() == "cyberpunk2077.exe":
        key = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as folder:
                for i in range(winreg.QueryInfoKey(folder)[0]):
                    try:
                        with winreg.OpenKey(folder, winreg.EnumKey(folder, i)) as sub:
                            if winreg.QueryValueEx(sub, "DisplayName")[0] == "Cyberpunk 2077":
                                yield str(Path(winreg.QueryValueEx(sub, "InstallLocation")[0]) / "bin/x64/Cyberpunk2077.exe")
                    except OSError:
                        pass
        except OSError:
            pass


def ubuntu_installed(name):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Lxss") as root:
            for index in range(winreg.QueryInfoKey(root)[0]):
                with winreg.OpenKey(root, winreg.EnumKey(root, index)) as key:
                    if winreg.QueryValueEx(key, "DistributionName")[0].lower() == name.lower():
                        return True
    except OSError:
        pass
    return False


def resolve(button):
    import glob
    name = os.path.expandvars(button["path"])
    if Path(name).is_absolute():
        return name if Path(name).is_file() else None
    if Path(name).name != name or os.name != "nt":
        return None
    args = button.get("args", [])
    if name.lower() == "wsl.exe" and len(args) >= 2 and args[0] == "-d":
        if not ubuntu_installed(args[1]):
            return None
    # Esclude la directory corrente dalla ricerca degli eseguibili.
    for pattern in LOCATIONS.get(button.get("detect"), []):
        for path in sorted(glob.glob(os.path.expandvars(pattern)), reverse=True):
            if Path(path).is_file():
                return path
    for path in registry_paths(name):
        if Path(path).is_absolute() and Path(path).is_file():
            return path
    for folder in os.get_exec_path():
        if Path(folder).is_absolute():
            path = Path(folder) / name
            if path.is_file():
                return str(path)
    return None


def prepare(config):
    public, actions = [], {}
    for profile in config["profiles"]:
        buttons = []
        public.append(dict(id=profile["id"], name=profile["name"], buttons=buttons))
        for b in profile["buttons"]:
            item = {key: b[key] for key in ("id", "name", "color", "icon", "enabled")}
            buttons.append(item)
            if not b["enabled"]:
                continue
            path = resolve(b) if b["type"] == "application" else None
            if b["type"] == "application" and not path:
                item["enabled"] = False
                continue
            actions[b["id"]] = (b, path)
    return public, actions


def launch(button, path):
    kind = button["type"]
    if kind == "application":
        subprocess.Popen([path, *button.get("args", [])], shell=False,
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
    elif kind == "url":
        if not webbrowser.open(button["url"]):
            raise OSError("Browser non disponibile")
    elif kind == "media":
        multimedia.send(button["action"])
    else:
        raise ValueError("Azione sconosciuta")
