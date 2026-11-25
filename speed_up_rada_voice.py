"""Patch Rada voice latency settings; preserve the rest of listener.py."""
from pathlib import Path
from datetime import datetime
import ast
import shutil

root = Path(__file__).resolve().parent
path = root / "voice" / "listener.py"
if not path.is_file():
    raise SystemExit("Save this script beside main.py in E:\rada_update.")
source = path.read_text(encoding="utf-8-sig")
ast.parse(source)
if "RADA_VOICE_LATENCY_V1" in source:
    raise SystemExit("Patch already installed. No files changed.")

old = "if silence < 10 and len(chunks) < 150:"
if source.count(old) != 1:
    raise SystemExit("Unexpected silence condition. No files changed; send current voice/listener.py.")
result = source.replace(old, "if silence < 5 and len(chunks) < 150:", 1)
lines = result.splitlines(keepends=True)
tree = ast.parse(result)
transcribes = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
              and isinstance(n.func, ast.Attribute) and n.func.attr == "transcribe"
              and isinstance(n.func.value, ast.Name) and n.func.value.id == "_MODEL"]
if len(transcribes) != 1:
    raise SystemExit("Expected one _MODEL.transcribe call. No files changed.")
call = transcribes[0]
assignments = [n for n in ast.walk(tree) if isinstance(n, ast.Assign) and n.value is call]
if len(assignments) != 1 or assignments[0].lineno != call.lineno:
    raise SystemExit("Unexpected transcribe statement. No files changed.")
assignment = assignments[0]
keywords = {k.arg for k in call.keywords}
if "temperature" in keywords:
    raise SystemExit("Temperature is already customized. No files changed; send current listener.py.")
# Locate the exact text collection in the supplied listener.
text_line = 'text = " ".join(s.text.strip() for s in segments).strip()'
matches = [i for i, line in enumerate(lines) if line.strip() == text_line]
if len(matches) != 1 or matches[0] < call.end_lineno - 1:
    raise SystemExit("Unexpected segment processing. No files changed.")
idx = matches[0]
indent = " " * assignment.col_offset
changes = [
    (idx + 1, indent + 'print(f"[voice] Recognition: {_rada_time.perf_counter() - _rada_started:.2f} s", flush=True)\n'),
    (call.end_lineno - 1, indent + '    temperature=0.0,\n'),
    (assignment.lineno - 1, indent + '# RADA_VOICE_LATENCY_V1\n' + indent + 'import time as _rada_time\n' + indent + '_rada_started = _rada_time.perf_counter()\n'),
]
for index, text in sorted(changes, reverse=True):
    lines.insert(index, text)
result = "".join(lines)
ast.parse(result)
backup = path.with_name(path.name + "." + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".bak")
shutil.copy2(path, backup)
path.write_text(result, encoding="utf-8")
print("Done: large-v3 preserved; end-of-speech wait 0.5 s; fixed temperature; timing enabled.")
print("Backup:", backup)
print("Test with: python main.py")
