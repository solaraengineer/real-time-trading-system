import logging

from django.apps import AppConfig

logger = logging.getLogger('logic')


class LogicConfig(AppConfig):
    name = 'logic'
    default_auto_field = 'django.db.models.BigAutoField'
