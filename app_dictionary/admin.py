from django.contrib import admin
from .models import Equipment

@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ('type', 'vendor', 'country_display', 'name', 'is_active')
    list_filter = ('type', 'is_active')
    search_fields = ('name', 'vendor__name', 'vendor__name_short')
    list_select_related = ('type', 'vendor__country')
    ordering = ('type', 'vendor', 'name')

    @admin.display(description='Страна производителя')
    def country_display(self, obj):
        return obj.vendor.country.name if obj.vendor and obj.vendor.country else '—'

    @admin.display(description='Производитель')
    def vendor_short(self, obj):
        if not obj.vendor:
            return '—'
        return obj.vendor.name_short or obj.vendor.name
