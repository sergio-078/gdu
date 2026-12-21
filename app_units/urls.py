from django.urls import path
from . import views

app_name = 'app_units'

urlpatterns = [
    # Главная страница app_units
    path('', views.UnitsTreeView.as_view(), name='units_tree'),

    # Список / карточка
    path('equipment/', views.EquipmentItemListView.as_view(), name='equipment_list'),
    path('equipment/<int:pk>/', views.EquipmentItemDetailView.as_view(), name='equipment_detail'),

    # Коммутаторы
    path('switch/', views.SwitchListView.as_view(), name='switch_list'),
    path('switch/create/', views.SwitchCreateView.as_view(), name='switch_create'),
    path('switch/<int:pk>/edit/', views.SwitchUpdateView.as_view(), name='switch_update'),
    path('switch/<int:pk>/delete/', views.SwitchDeleteView.as_view(), name='switch_delete'),

    # Маршрутизаторы
    path('router/', views.RouterListView.as_view(), name='router_list'),
    path('router/create/', views.RouterCreateView.as_view(), name='router_create'),
    path('router/<int:pk>/edit/', views.RouterUpdateView.as_view(), name='router_update'),
    path('router/<int:pk>/delete/', views.RouterDeleteView.as_view(), name='router_delete'),

    # Перемещение
    path('equipment/<int:pk>/move/', views.MoveEquipmentView.as_view(), name='equipment_move'),

    # История поля
    path('field-history/<str:model_name>/<int:pk>/<str:field_name>/',
         views.FieldHistoryView.as_view(), name='field_history'),

    # AJAX endpoints
    path('api/modifications/', views.ModificationsByEquipmentView.as_view(), name='api_modifications'),
    path('api/location-tree/', views.LocationTreeView.as_view(), name='api_location_tree'),
    path('api/responsibility-options/', views.ResponsibilityOptionsView.as_view(), name='api_responsibility_options'),

    # AJAX: возвращает список дочерних узлов для каскадного выбора места.
    path('api/place-options/', views.PlaceOptionsView.as_view(), name='api_place_options'),
    
]
