import pathlib
p = pathlib.Path("selftest.py")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")
old = '    return "PASS", f"образец голоса: {ref.stat().st_size / 1024:.0f} КБ"\n'
new = '''    size = ref.stat().st_size
    if size < 10240:
        return "FAIL", f"voice_reference.wav пустой или повреждён ({size} байт): запишите образец заново"
    try:
        import soundfile as sf
        seconds = sf.info(str(ref)).duration
    except Exception as exc:
        return "FAIL", f"образец не читается: {exc}"
    if seconds < 6:
        return "WARN", f"образец {seconds:.1f} c, рекомендуется 6-30 c"
    return "PASS", f"образец голоса: {seconds:.1f} c, {size / 1024:.0f} КБ"
'''
n = text.count(old)
if n == 1:
    text = text.replace(old, new)
    p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
print("патч тестера:", "OK" if n == 1 else f"НЕ ПРИМЕНЁН ({n})")
