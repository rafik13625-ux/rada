import pathlib
path = "voice/listener.py"
raw = pathlib.Path(path).read_bytes().decode("utf-8-sig")
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")

block = '''APPDATA_MODELS = Path(os.environ.get("APPDATA", ".")) / "Rada" / "models" / "whisper"


def whisper_source(name):
    snaps = ROOT / "models" / "whisper" / f"models--Systran--faster-whisper-{name}" / "snapshots"
    if snaps.is_dir():
        found = [p for p in snaps.iterdir() if p.is_dir()]
        if found:
            return str(found[0])
    return name


'''
n = text.count(block)
print("копий блока:", n)
if n == 2:
    text = text.replace(block, "", 1)
    if crlf:
        text = text.replace("\n", "\r\n")
    pathlib.Path(path).write_bytes(text.encode("utf-8"))
    print("лишняя копия удалена")
