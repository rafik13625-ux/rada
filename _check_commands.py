from services.binding_service import BindingService
from apps.app_finder import AppIndex

service = BindingService(AppIndex())
print(service.handle("открой сайт google.com"))
print(service.handle("открой папку загрузки"))
