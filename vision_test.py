import base64, io, time
from PIL import ImageGrab
from llama_cpp import Llama
from llama_cpp.llama_chat_format import Qwen25VLChatHandler

time.sleep(3)
img = ImageGrab.grab()
img.thumbnail((640, 360))
buf = io.BytesIO()
img.save(buf, format="JPEG", quality=80)
uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

handler = Qwen25VLChatHandler(clip_model_path="models/vision/mmproj-Qwen2.5-VL-3B-Instruct-f16.gguf", verbose=False)
llm = Llama(model_path="models/vision/Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf",
            chat_handler=handler, n_ctx=2048, n_threads=4, verbose=False)
t = time.time()
r = llm.create_chat_completion(messages=[{"role": "user", "content": [
    {"type": "image_url", "image_url": {"url": uri}},
    {"type": "text", "text": "Опиши по-русски, что на экране, в 2 предложениях."}]}],
    max_tokens=80)
print(r["choices"][0]["message"]["content"])
print("секунд:", round(time.time() - t, 1))
