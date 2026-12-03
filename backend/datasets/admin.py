from django.contrib import admin
from .models import DataProcessingLog, DatasetUpload

admin.site.register([DatasetUpload, DataProcessingLog])
