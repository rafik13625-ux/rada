from __future__ import annotations

import keyboard


class HotkeyService:
    def __init__(self, settings: dict, handlers: dict):
        self.settings = settings
        self.handlers = handlers
        self.registered = []

    def start(self):
        self.stop()

        hotkeys = self.settings.get("hotkeys", {})

        for action, shortcut in hotkeys.items():
            if not shortcut:
                continue

            handler = self.handlers.get(action)

            if handler is None:
                continue

            keyboard.add_hotkey(
                shortcut,
                handler,
                suppress=False,
            )
            self.registered.append(shortcut)

    def stop(self):
        for shortcut in self.registered:
            try:
                keyboard.remove_hotkey(shortcut)
            except Exception:
                pass

        self.registered.clear()