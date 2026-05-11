from django.contrib import admin
from .models import *

admin.site.register(UserProfile)
admin.site.register(Barangay)
admin.site.register(WasteType)
admin.site.register(WasteCollection)
admin.site.register(Landfill)
