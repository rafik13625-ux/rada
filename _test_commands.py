from services.binding_service import BindingService
from apps.app_finder import AppIndex

service = BindingService(AppIndex())

for text in [
    "открой папку загрузки",
    "открой папку документы",
    "открой сайт google.com",
]:
    print(text, "->", service.handle(text))
