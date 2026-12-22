import os
import re

from faugus import core, path_manager

EXE_WM_CLASS_MIN_VERSIONS = {"GE-Proton": (11, 13)}


def proton_names_windows_by_exe(runner):
    if not runner:
        return False
    folder = path_manager.find_compatibilitytool(runner)
    if folder is None:
        return False
    try:
        tokens = (folder / "version").read_text().split()
    except (OSError, ValueError):
        return False
    if not tokens:
        return False
    match = re.fullmatch(r"(\D+)(\d+)-(\d+)", tokens[-1])
    if not match or match.group(1) not in EXE_WM_CLASS_MIN_VERSIONS:
        return False
    version = (int(match.group(2)), int(match.group(3)))
    return version >= EXE_WM_CLASS_MIN_VERSIONS[match.group(1)]


def launch_umu_game_id(game, runner):
    gameid = game.get("gameid", "")
    if game.get("steam_app") or not proton_names_windows_by_exe(runner):
        return core.umu_game_id(gameid)
    return "umu-default"


def launch_argument(launch_arguments, name):
    match = re.search(rf'(?:^|\s){name}=["\']?(\S+?)["\']?(?:\s|$)', launch_arguments)
    return match.group(1) if match else None


def shortcut_wm_class(game):
    if game.get("runner") == "Steam":
        return None
    launch_arguments = game.get("launch_arguments", "") or ""
    override = launch_argument(launch_arguments, "FAUGUS_WM_CLASS")
    if override:
        return override
    if not game.get("steam_app") and proton_names_windows_by_exe(core.resolve_game_runner(game.get("runner", ""))):
        umu_id = launch_argument(launch_arguments, "GAMEID") or "umu-default"
        app_id = umu_id[4:] if re.fullmatch(r"umu-\w+", umu_id) else "0"
        if app_id in ("default", "0"):
            exe = os.path.basename(core.expand_path(game.get("path", "") or "")).lower()
            return exe if exe.endswith(".exe") else None
    return core.game_wm_class(game)


def refresh_shortcut_wm_class(game, shortcut_dirs=None):
    gameid = game.get("gameid", "")
    if not gameid:
        return
    if shortcut_dirs is None:
        shortcut_dirs = [path_manager.APP_DIR, path_manager.DESKTOP_DIR]
    wm_class = shortcut_wm_class(game)
    wanted = f"StartupWMClass={wm_class}" if wm_class else None
    for shortcut_dir in shortcut_dirs:
        if not shortcut_dir:
            continue
        shortcut = os.path.join(shortcut_dir, f"{gameid}.desktop")
        try:
            with open(shortcut, encoding="utf-8") as f:
                lines = f.read().splitlines()
        except (OSError, ValueError):
            continue
        updated = []
        placed = False
        for line in lines:
            if line.startswith("StartupWMClass="):
                if wanted and not placed:
                    updated.append(wanted)
                    placed = True
                continue
            updated.append(line)
        if wanted and not placed:
            updated.append(wanted)
        if updated == lines:
            continue
        try:
            with open(shortcut, "w", encoding="utf-8") as f:
                f.write("\n".join(updated) + "\n")
        except OSError:
            continue
