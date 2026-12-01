import shutil, pathlib

path = "voice/listener.py"
p = pathlib.Path(path)
raw = p.read_bytes().decode("utf-8-sig")
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")
bak = pathlib.Path(path + ".bak_opt")
if not bak.exists():
    shutil.copy2(path, bak)

old = '            device = int(device) if device not in (None, "") else None\n'
new = old + '''            if device is not None and device < 0:
                device = None
            if device is None:
                default_input = sd.default.device[0]
                if default_input is None or default_input < 0:
                    inputs = [
                        i for i, d in enumerate(sd.query_devices())
                        if d.get("max_input_channels", 0) > 0
                    ]
                    if not inputs:
                        raise RuntimeError(
                            "Микрофон не найден: проверьте звук и разрешения Windows"
                        )
                    device = inputs[0]
'''
n = text.count(old)
if n == 1:
    text = text.replace(old, new)
print("защита микрофона:", "OK" if n == 1 else f"НЕ ПРИМЕНЕНО (найдено {n})")
if crlf:
    text = text.replace("\n", "\r\n")
p.write_bytes(text.encode("utf-8"))
