from django.apps import AppConfig

from gobotany.settings import SHARE_SECTION_NAME

class PlantShareConfig(AppConfig):
    name = 'gobotany.plantshare'
    verbose_name = SHARE_SECTION_NAME