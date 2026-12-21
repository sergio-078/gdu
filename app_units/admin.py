from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin
from .models import EquipmentItem, Switch, EquipmentPort, PowerSupplyUnit, MovementHistory

admin.site.register(EquipmentItem, SimpleHistoryAdmin)
admin.site.register(Switch, SimpleHistoryAdmin)
admin.site.register(EquipmentPort, SimpleHistoryAdmin)
admin.site.register(PowerSupplyUnit, SimpleHistoryAdmin)
admin.site.register(MovementHistory, SimpleHistoryAdmin)
