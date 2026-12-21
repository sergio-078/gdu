from django.urls import path
from . import views

app_name = 'app_dictionary'

urlpatterns = [
    # тестовая страница
    path('', views.base, name='test'),



    # Главная страница (реестр заявок)
    # path('', views.EventListView.as_view(), name='event_list'),

    # Справочники

    
    # Создание заявки
    # path('create/', views.EventCreateView.as_view(), name='event_create'),
    
    # # Детальный просмотр заявки
    # path('<int:pk>/', views.EventDetailView.as_view(), name='event_detail'),
    
    # # Редактирование заявки
    # path('<int:pk>/edit/', views.EventUpdateView.as_view(), name='event_update'),
    
    # # Отправка на согласование
    # path('<int:pk>/submit/', views.event_submit, name='event_submit'),
    
    # # Согласование заявки
    # path('<int:pk>/approve/', views.event_approve, name='event_approve'),
    
    # # Отправка на доработку
    # path('<int:pk>/reject/', views.event_reject, name='event_reject'),
    
    # # Отмена заявки
    # path('<int:pk>/cancel/', views.event_cancel, name='event_cancel'),
    
    # # Загрузка файлов
    # path('<int:pk>/add_document/', views.add_document, name='add_document'),
    # path('document/<int:pk>/delete/', views.delete_document, name='delete_document'),

    # ===================================================================
    # Страница с историей создания/изменения записей
    # ===================================================================
    path('field-history/<str:model_name>/<int:pk>/<str:field_name>/',
         views.FieldHistoryView.as_view(), name='field_history'),


    # ============================================================
    # СПРАВОЧНИКИ (namespace app_dictionary:, имя = <model_name>_<action>)
    # ============================================================

    # TerritorialSubject
    path('territorial-subject/', views.TerritorialSubjectListView.as_view(), name='territorial_subject_list'),
    path('dictionaries/territorial-subject/create/', views.TerritorialSubjectCreateView.as_view(), name='territorial_subject_create'),
    path('dictionaries/territorial-subject/<int:pk>/edit/', views.TerritorialSubjectUpdateView.as_view(), name='territorial_subject_update'),
    path('dictionaries/territorial-subject/<int:pk>/delete/', views.TerritorialSubjectDeleteView.as_view(), name='territorial_subject_delete'),

    # TerritorialRegion
    path('dictionaries/territorial-region/', views.TerritorialRegionListView.as_view(), name='territorial_region_list'),
    path('dictionaries/territorial-region/create/', views.TerritorialRegionCreateView.as_view(), name='territorial_region_create'),
    path('dictionaries/territorial-region/<int:pk>/edit/', views.TerritorialRegionUpdateView.as_view(), name='territorial_region_update'),
    path('dictionaries/territorial-region/<int:pk>/delete/', views.TerritorialRegionDeleteView.as_view(), name='territorial_region_delete'),

    # Territory
    path('dictionaries/territory/', views.TerritoryListView.as_view(), name='territory_list'),
    path('dictionaries/territory/create/', views.TerritoryCreateView.as_view(), name='territory_create'),
    path('dictionaries/territory/<int:pk>/edit/', views.TerritoryUpdateView.as_view(), name='territory_update'),
    path('dictionaries/territory/<int:pk>/delete/', views.TerritoryDeleteView.as_view(), name='territory_delete'),

    # Area
    path('dictionaries/area/', views.AreaListView.as_view(), name='area_list'),
    path('dictionaries/area/create/', views.AreaCreateView.as_view(), name='area_create'),
    path('dictionaries/area/<int:pk>/edit/', views.AreaUpdateView.as_view(), name='area_update'),
    path('dictionaries/area/<int:pk>/delete/', views.AreaDeleteView.as_view(), name='area_delete'),

    # Building
    path('dictionaries/building/', views.BuildingListView.as_view(), name='building_list'),
    path('dictionaries/building/create/', views.BuildingCreateView.as_view(), name='building_create'),
    path('dictionaries/building/<int:pk>/edit/', views.BuildingUpdateView.as_view(), name='building_update'),
    path('dictionaries/building/<int:pk>/delete/', views.BuildingDeleteView.as_view(), name='building_delete'),

    # Room
    path('dictionaries/room/', views.RoomListView.as_view(), name='room_list'),
    path('dictionaries/room/create/', views.RoomCreateView.as_view(), name='room_create'),
    path('dictionaries/room/<int:pk>/edit/', views.RoomUpdateView.as_view(), name='room_update'),
    path('dictionaries/room/<int:pk>/delete/', views.RoomDeleteView.as_view(), name='room_delete'),

    # TelecomBox
    path('dictionaries/telecom-box/', views.TelecomBoxListView.as_view(), name='telecom_box_list'),
    path('dictionaries/telecom-box/create/', views.TelecomBoxCreateView.as_view(), name='telecom_box_create'),
    path('dictionaries/telecom-box/<int:pk>/edit/', views.TelecomBoxUpdateView.as_view(), name='telecom_box_update'),
    path('dictionaries/telecom-box/<int:pk>/delete/', views.TelecomBoxDeleteView.as_view(), name='telecom_box_delete'),

    path('dictionaries/tree/', views.DictionaryTreeView.as_view(), name='dictionary_tree'),

    # Оборудование:
    path('equipment/', views.EquipmentListView.as_view(), name='equipment_list'),
    path('equipment/create/', views.EquipmentCreateView.as_view(), name='equipment_create'),
    path('equipment/<int:pk>/update/', views.EquipmentUpdateView.as_view(), name='equipment_update'),
    path('equipment/<int:pk>/delete/', views.EquipmentDeleteView.as_view(), name='equipment_delete'),

    # Страна:
    path('country/', views.CountryListView.as_view(), name='country_list'),
    path('country/create/', views.CountryCreateView.as_view(), name='country_create'),
    path('country/<int:pk>/update/', views.CountryUpdateView.as_view(), name='country_update'),
    path('country/<int:pk>/delete/', views.CountryDeleteView.as_view(), name='country_delete'),

    # Производитель:
    path('manufacturer/', views.ManufacturerListView.as_view(), name='manufacturer_list'),
    path('manufacturer/create/', views.ManufacturerCreateView.as_view(), name='manufacturer_create'),
    path('manufacturer/<int:pk>/update/', views.ManufacturerUpdateView.as_view(), name='manufacturer_update'),
    path('manufacturer/<int:pk>/delete/', views.ManufacturerDeleteView.as_view(), name='manufacturer_delete'),

    # Тип оборудования:
    path('type/', views.TypeListView.as_view(), name='type_list'),
    path('type/create/', views.TypeCreateView.as_view(), name='type_create'),
    path('type/<int:pk>/update/', views.TypeUpdateView.as_view(), name='type_update'),
    path('type/<int:pk>/delete/', views.TypeDeleteView.as_view(), name='type_delete'),

    # Статус оборудования:
    path('status/', views.StatusListView.as_view(), name='status_list'),
    path('status/create/', views.StatusCreateView.as_view(), name='status_create'),
    path('status/<int:pk>/update/', views.StatusUpdateView.as_view(), name='status_update'),
    path('status/<int:pk>/delete/', views.StatusDeleteView.as_view(), name='status_delete'),

    # Наименование сервиса:
    path('service/', views.ServiceListView.as_view(), name='service_list'),
    path('service/create/', views.ServiceCreateView.as_view(), name='service_create'),
    path('service/<int:pk>/update/', views.ServiceUpdateView.as_view(), name='service_update'),
    path('service/<int:pk>/delete/', views.ServiceDeleteView.as_view(), name='service_delete'),

    # Нарушения сервиса:
    path('service-violation/', views.ServiceViolationListView.as_view(), name='service_violation_list'),
    path('service-violation/create/', views.ServiceViolationCreateView.as_view(), name='service_violation_create'),
    path('service-violation/<int:pk>/update/', views.ServiceViolationUpdateView.as_view(), name='service_violation_update'),
    path('service-violation/<int:pk>/delete/', views.ServiceViolationDeleteView.as_view(), name='service_violation_delete'),

    # Виды работ:
    path('work-type/', views.WorkTypeListView.as_view(), name='work_type_list'),
    path('work-type/create/', views.WorkTypeCreateView.as_view(), name='work_type_create'),
    path('work-type/<int:pk>/update/', views.WorkTypeUpdateView.as_view(), name='work_type_update'),
    path('work-type/<int:pk>/delete/', views.WorkTypeDeleteView.as_view(), name='work_type_delete'),

    # Подразделения Общества:
    path('division-company/', views.DivisionCompanyListView.as_view(), name='division_company_list'),
    path('division-company/create/', views.DivisionCompanyCreateView.as_view(), name='division_company_create'),
    path('division-company/<int:pk>/update/', views.DivisionCompanyUpdateView.as_view(), name='division_company_update'),
    path('division-company/<int:pk>/delete/', views.DivisionCompanyDeleteView.as_view(), name='division_company_delete'),

    # Подразделения УС:
    path('division-us/', views.DivisionUSListView.as_view(), name='division_us_list'),
    path('division-us/create/', views.DivisionUSCreateView.as_view(), name='division_us_create'),
    path('division-us/<int:pk>/update/', views.DivisionUSUpdateView.as_view(), name='division_us_update'),
    path('division-us/<int:pk>/delete/', views.DivisionUSDeleteView.as_view(), name='division_us_delete'),

    # Контрагенты:
    path('partner/', views.PartnerListView.as_view(), name='partner_list'),
    path('partner/create/', views.PartnerCreateView.as_view(), name='partner_create'),
    path('partner/<int:pk>/update/', views.PartnerUpdateView.as_view(), name='partner_update'),
    path('partner/<int:pk>/delete/', views.PartnerDeleteView.as_view(), name='partner_delete'),

    # Роли:
    path('role/', views.RoleListView.as_view(), name='role_list'),
    path('role/create/', views.RoleCreateView.as_view(), name='role_create'),
    path('role/<int:pk>/update/', views.RoleUpdateView.as_view(), name='role_update'),
    path('role/<int:pk>/delete/', views.RoleDeleteView.as_view(), name='role_delete'),

    # Должности:
    path('post-user/', views.PostUserListView.as_view(), name='post_user_list'),
    path('post-user/create/', views.PostUserCreateView.as_view(), name='post_user_create'),
    path('post-user/<int:pk>/update/', views.PostUserUpdateView.as_view(), name='post_user_update'),
    path('post-user/<int:pk>/delete/', views.PostUserDeleteView.as_view(), name='post_user_delete'),

    # Пользователи УС:
    path('user-dictionary/', views.UserDictionaryListView.as_view(), name='user_dictionary_list'),
    path('user-dictionary/create/', views.UserDictionaryCreateView.as_view(), name='user_dictionary_create'),
    path('user-dictionary/<int:pk>/update/', views.UserDictionaryUpdateView.as_view(), name='user_dictionary_update'),
    path('user-dictionary/<int:pk>/delete/', views.UserDictionaryDeleteView.as_view(), name='user_dictionary_delete'),

        # Типы портов:
    path('port-type/', views.PortTypeListView.as_view(), name='port_type_list'),
    path('port-type/create/', views.PortTypeCreateView.as_view(), name='port_type_create'),
    path('port-type/<int:pk>/update/', views.PortTypeUpdateView.as_view(), name='port_type_update'),
    path('port-type/<int:pk>/delete/', views.PortTypeDeleteView.as_view(), name='port_type_delete'),

    # Напряжения БП:
    path('power-voltage/', views.PowerVoltageListView.as_view(), name='power_voltage_list'),
    path('power-voltage/create/', views.PowerVoltageCreateView.as_view(), name='power_voltage_create'),
    path('power-voltage/<int:pk>/update/', views.PowerVoltageUpdateView.as_view(), name='power_voltage_update'),
    path('power-voltage/<int:pk>/delete/', views.PowerVoltageDeleteView.as_view(), name='power_voltage_delete'),

    # Модификации оборудования:
    path('equipment-modification/', views.EquipmentModificationListView.as_view(), name='equipment_modification_list'),
    path('equipment-modification/create/', views.EquipmentModificationCreateView.as_view(), name='equipment_modification_create'),
    path('equipment-modification/<int:pk>/update/', views.EquipmentModificationUpdateView.as_view(), name='equipment_modification_update'),
    path('equipment-modification/<int:pk>/delete/', views.EquipmentModificationDeleteView.as_view(), name='equipment_modification_delete'),

    # Типы мест установки:
    path('location-type/', views.LocationTypeListView.as_view(), name='location_type_list'),
    path('location-type/create/', views.LocationTypeCreateView.as_view(), name='location_type_create'),
    path('location-type/<int:pk>/update/', views.LocationTypeUpdateView.as_view(), name='location_type_update'),
    path('location-type/<int:pk>/delete/', views.LocationTypeDeleteView.as_view(), name='location_type_delete'),

]
