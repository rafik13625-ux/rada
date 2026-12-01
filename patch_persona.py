import pathlib, shutil, sys

p = pathlib.Path("core/local_ai.py")
s = p.read_text(encoding="utf-8")
if "def load_persona" in s:
    print("уже применено")
    sys.exit()
shutil.copyfile(p, "core/local_ai.py.bak")

block = r'''PERSONA_FILE = Path(__file__).resolve().parent.parent / "data" / "persona.txt"

COMMAND_RULES = "\n".join([
    "Если пользователь явно просит открыть приложение, сайт, файл, папку или отправить сообщение, верни строго JSON:",
    "",
    '{"action": "open_app", "target": "калькулятор"}',
    '{"action": "open_url", "target": "https://youtube.com"}',
    '{"action": "send_message", "messenger": "телеграм", "contact": "геко", "message": "тест"}',
    "",
    "Во всех остальных случаях (приветствие, «как дела», вопросы, болтовня) отвечай обычным текстом, в характере.",
    "Никогда не пиши «не могу понять запрос»: если не уверена, просто поддержи разговор.",
    "Не используй JSON, если пользователь просто разговаривает.",
])


def load_persona() -> str:
    try:
        persona = PERSONA_FILE.read_text(encoding="utf-8").strip()
    except Exception:
        return SYSTEM_PROMPT
    return persona + "\n\n" + COMMAND_RULES


'''
s = s.replace("_llm = None\n", block + "_llm = None\n", 1)
s = s.replace("build_system_prompt(SYSTEM_PROMPT)", "build_system_prompt(load_persona())", 1)
s = s.replace("temperature=0.3", "temperature=0.6", 1)
p.write_text(s, encoding="utf-8")
print("готово")
