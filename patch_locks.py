import re, shutil, pathlib

def patch(path, steps):
    p = pathlib.Path(path)
    raw = p.read_bytes().decode("utf-8-sig")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    bak = pathlib.Path(path + ".bak_opt")
    if not bak.exists():
        shutil.copy2(path, bak)
    for name, old, new in steps:
        n = text.count(old)
        if n == 1:
            text = text.replace(old, new)
        print(f"{path}: {name}: {'OK' if n == 1 else 'НЕ ПРИМЕНЕНО (найдено ' + str(n) + ')'}")
    if crlf:
        text = text.replace("\n", "\r\n")
    p.write_bytes(text.encode("utf-8"))

patch("core/local_ai.py", [
    ("import threading", "import json\nfrom pathlib import Path\n",
     "import json\nimport threading\nfrom pathlib import Path\n"),
    ("замок", "_llm = None\n", "_llm = None\n_lock = threading.RLock()\n"),
    ("get_model", "def get_model():\n    global _llm\n\n    if _llm is None:",
     "def get_model():\n    with _lock:\n        return _get_model_locked()\n\n\ndef _get_model_locked():\n    global _llm\n\n    if _llm is None:"),
    ("ask_local_ai",
     "    llm = get_model()\n\n    response = llm.create_chat_completion(\n        messages=build_messages(text),\n        max_tokens=180,\n        temperature=0.3,\n    )\n",
     "    messages = build_messages(text)\n\n    with _lock:\n        llm = _get_model_locked()\n        response = llm.create_chat_completion(\n            messages=messages,\n            max_tokens=180,\n            temperature=0.3,\n        )\n"),
])

patch("services/memory_service.py", [
    ("import time", "import threading\nfrom pathlib import Path\n",
     "import threading\nimport time\nfrom pathlib import Path\n"),
    ("повторы замены",
     "    tmp.replace(path)\n",
     "    for attempt in range(6):\n        try:\n            tmp.replace(path)\n            return\n        except PermissionError:\n            if attempt == 5:\n                raise\n            time.sleep(0.1 * (attempt + 1))\n"),
])
