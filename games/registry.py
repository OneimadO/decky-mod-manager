"""Static allowlist. Each game owns its adapter and state, never arbitrary user commands."""
from dataclasses import dataclass
from pathlib import Path
import re

@dataclass(frozen=True)
class Game:
    id: str
    name: str
    provider: str
    appid: str
    data_dir: str
    worker: str
    mods: tuple
    retired: tuple = ()
    actions: tuple = ()
    extra: tuple = ()
    def allows(self, action):
        if not isinstance(action, str): return False
        if action in self.actions or action in self.extra: return True
        if re.fullmatch(r"save:[a-f0-9]{16}", action): return self.id == "gtaiv"
        op, sep, key = action.partition(":")
        if not sep: return False
        return ((op == "on" and key in self.mods) or
                (op in ("purge_mod", "remove_mod", "purge_download") and key in self.mods+self.retired) or
                (op in ("off", "verify", "confirm") and key in self.mods+self.retired))

GAMES = {"gtaiv": Game(
    "gtaiv", "Grand Theft Auto IV", "Steam", "12210",
    ".local/share/gtaiv-deck-rp", "games/gtaiv/worker.py",
    ("fusionfix","unlocked","textures","cars","population","native","trainer","dayl","pedactions"),
    ("hook","overhaul","activities","survival"),
    ("base","prepare_proton","repair_windows","safe_launch","measure","clean","cache","clean_proton",
     "save","save_remove","trainer","install_protontricks","verify","downloads_clean","archives_clean","auto_downloads_on","auto_downloads_off"),
    ("pop:0","pop:15","pop:25","pop:40"))}
