import json, pathlib
for f in ("data/settings.json", "dist_small/Rada/data/settings.json"):
    p = pathlib.Path(f)
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    d["whisper_model"] = "base"
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f, "->", d["whisper_model"])
