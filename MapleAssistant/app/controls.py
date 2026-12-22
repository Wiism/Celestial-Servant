"""Shared action bindings for the assistant. No key names in feature logic."""

import json

DEFAULTS = {
    "lower_threshold": "f3",
    "raise_threshold": "f4",
    "reload_prices": "f7",
    "toggle_overlay": "f9",
    "save_capture": "f10",
    "exit": "f12",
    "mode": "f1",
    "session": "f2",
    "reset": "f5",
    "balance": "f6",
}


def write_settings(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def configure(path, keyboard):
    data = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    data.setdefault("green_above_percent", 10)
    if not 0 <= data["green_above_percent"] <= 99:
        raise ValueError("Choose a green cutoff from 0 to 99")
    custom = data.get("hotkeys", {})
    if not isinstance(custom, dict) or custom.keys() - DEFAULTS.keys():
        raise ValueError("Check hotkey action names in settings.json")
    bindings = {**DEFAULTS, **custom}
    used = {}
    for action, key in bindings.items():
        if not isinstance(key, str) or not key.strip() or "," in key:
            raise ValueError(f"Expected one shortcut for {action}")
        key = "+".join(part.strip().lower() for part in key.split("+"))
        try:
            combo = keyboard.parse_hotkey(key)[0]
            signature = frozenset(frozenset(codes) for codes in combo)
        except Exception as exc:
            raise ValueError(f"Invalid shortcut for {action}: {key}") from exc
        if not signature or not all(signature) or len(combo) != len(signature):
            raise ValueError(f"Invalid shortcut for {action}: {key}")
        if signature in used:
            raise ValueError(
                f"{action} and {used[signature]} use the same shortcut: {key}"
            )
        used[signature] = action
        bindings[action] = key
    if data.get("hotkeys") != bindings:
        data["hotkeys"] = bindings
        write_settings(path, data)
    return data


def hint(bindings):
    return "    ".join(
        f"{bindings[k].upper()} {label}"
        for k, label in zip(
            DEFAULTS,
            ("Lower", "Raise", "Reload", "Overlay", "Capture", "Exit", "Training"),
        )
    )
