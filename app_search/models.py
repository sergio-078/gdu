from django.db import models


class SearchSettings(models.Model):
    """
    Пустая модель-маркер: используется только для регистрации permission
    `can_search` в приложении app_search.
    """
    class Meta:
        verbose_name = 'Настройки поиска'
        verbose_name_plural = 'Настройки поиска'
        permissions = [
            ('can_search', 'Может пользоваться поиском'),
        ]
