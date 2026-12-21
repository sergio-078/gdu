# Create your views here.
from django.apps import apps
from django.views import View
from django.shortcuts import render, get_object_or_404, redirect
from django.views.generic import DeleteView, ListView, DetailView, CreateView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib import messages
from django.urls import reverse_lazy
from django.db.models import Q
from django.utils import timezone
from datetime import datetime, timedelta
from django.http import JsonResponse, HttpResponseRedirect

from .models import (
    TerritorialSubject, TerritorialRegion, Territory, Area, Building,
    Room, TelecomBox, Equipment, Country, Manufacturer, Type, Status,
    Service, ServiceViolation, WorkType, DivisionCompany, DivisionUS,
    Partner, Role, PostUser, UserDictionary, PortType, PowerVoltage,
    EquipmentModification, LocationType
)

from .forms import (
    TerritorialSubjectForm, TerritorialRegionForm, TerritoryForm, AreaForm, BuildingForm,
    RoomForm, TelecomBoxForm, EquipmentForm, CountryForm, ManufacturerForm, TypeForm,
    StatusForm, ServiceForm, ServiceViolationForm, WorkTypeForm, DivisionCompanyForm,
    DivisionUSForm, PartnerForm, RoleForm, PostUserForm, UserDictionaryForm,
    PortTypeForm, PowerVoltageForm, EquipmentModificationForm, LocationTypeForm
)

from django.shortcuts import render


# ===================================================================
# Временное представление
# ===================================================================
def base(request):
    """Временное представление: отдаёт пустую страницу."""
    from django.shortcuts import render
    return render(request, 'base.html')


# ===================================================================
# Страница с историей создания/изменения записей
# ===================================================================

class FieldHistoryView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = 'app_dictionary.can_edit_dictionaries'
    raise_exception = True

    @property
    def MODELS(self):
        """Автоматически собирает все модели приложения, у которых есть history."""
        return {
            m._meta.model_name: m
            for m in apps.get_app_config('app_dictionary').get_models()
            if hasattr(m, 'history')
        }

    # Словарь для читаемых названий полей (оставляем ручным — подписи всё равно писать)
    FIELD_LABELS = {
        'name': 'Наименование',
        'name_short': 'Краткое наименование',
        'type': 'Тип',
        'vendor': 'Производитель',
        'vendor_country': 'Страна производителя',
        'country': 'Страна производителя',
        'comment': 'Примечание',
        'contact': 'Контакт',
        'post': 'Должность',
        'division': 'Подразделение',
    }

    def get(self, request, model_name, pk, field_name):
        model_class = self.MODELS.get(model_name)
        if not model_class:
            return render(request, 'field_history.html', {'error': 'Модель не найдена'})

        obj = get_object_or_404(model_class, pk=pk)

        # Текущее значение поля (с учётом связей)
        value = self.get_field_value(obj, field_name)

        # История изменений для этого объекта
        history_queryset = obj.history.all()

        history = []
        for record in history_queryset:
            if record.prev_record:
                old_value = self.get_field_value(record.prev_record, field_name)
                new_value = self.get_field_value(record, field_name)
                if old_value != new_value:
                    history.append({
                        'date': record.history_date,
                        'user': record.history_user,
                        'old': old_value,
                        'new': new_value,
                    })
            elif record.history_type == '+':  # Первая запись (создание)
                history.append({
                    'date': record.history_date,
                    'user': record.history_user,
                    'old': '—',
                    'new': self.get_field_value(record, field_name),
                })

        context = {
            'object': obj,
            'field_label': self.FIELD_LABELS.get(field_name, field_name),
            'current_value': value,
            'history': history,
        }
        return render(request, 'field_history.html', context)

    def get_field_value(self, obj, field_name):
        """Вспомогательный метод для извлечения значения поля, включая связи."""
        if field_name == 'vendor_country':
            return obj.vendor.country.name if obj.vendor and obj.vendor.country else '—'
        if field_name == 'vendor':
            return (obj.vendor.name_short or obj.vendor.name) if obj.vendor else '—'
        if field_name == 'type':
            return obj.type.name if obj.type else '—'
        return getattr(obj, field_name, '—')


# ===================================================================
# Базовые классы для справочников
# ===================================================================
class DictionaryPrefixMixin:
    """Проверяет и нормализует url_prefix, кладёт list_url в контекст."""
    url_prefix = None

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        prefix = self.url_prefix
        if not prefix:
            raise ValueError(f'{self.__class__.__name__}: не задан url_prefix')
        context['list_url'] = f'app_dictionary:{prefix}_list'
        return context


class DictionaryListView(DictionaryPrefixMixin, LoginRequiredMixin,
                         PermissionRequiredMixin, ListView):
    permission_required = 'app_dictionary.can_edit_dictionaries'
    raise_exception = True
    template_name = 'dictionary_list.html'
    paginate_by = 20

    # ----------------------------------------------------------------
    # select_related — как раньше
    # ----------------------------------------------------------------
    SELECT_RELATED_MAP = {
        'TerritorialSubject': (),
        'TerritorialRegion':  ('territorial_subject',),
        'Territory':          ('territorial_region__territorial_subject',),
        'Area':               ('territory__territorial_region__territorial_subject',),
        'Building':           ('area__territory__territorial_region__territorial_subject',),
        'Room':               ('building__area__territory__territorial_region__territorial_subject',),
        'TelecomBox':         ('room__building__area__territory__territorial_region__territorial_subject',),
    }

    CHAIN_ORDER = {
        'TerritorialSubject': ['name'],
        'TerritorialRegion':  ['territorial_subject__name', 'name'],
        'Territory':          ['territorial_region__territorial_subject__name',
                               'territorial_region__name', 'name'],
        'Area':               ['territory__territorial_region__territorial_subject__name',
                               'territory__territorial_region__name',
                               'territory__name', 'name'],
        'Building':           ['area__territory__territorial_region__territorial_subject__name',
                               'area__territory__territorial_region__name',
                               'area__territory__name',
                               'area__name', 'name'],
        'Room':               ['building__area__territory__territorial_region__territorial_subject__name',
                               'building__area__territory__territorial_region__name',
                               'building__area__territory__name',
                               'building__area__name',
                               'building__name', 'name'],
        'TelecomBox':         ['room__building__area__territory__territorial_region__territorial_subject__name',
                               'room__building__area__territory__territorial_region__name',
                               'room__building__area__territory__name',
                               'room__building__area__name',
                               'room__building__name',
                               'room__name', 'name'],
    }

    # ----------------------------------------------------------------
    # Фильтры: для каждой модели — какие уровни можно фильтровать.
    # Значение = (label, lookup-путь, ключ справочника для options).
    # lookup-путь — как обращаться к полю через цепочку FK.
    # ----------------------------------------------------------------
    FILTERS_MAP = {
        'TerritorialSubject': [],   # у корня фильтровать нечего
        'TerritorialRegion': [
            ('subject', 'Субъект территории', 'territorial_subject'),
        ],
        'Territory': [
            ('subject',  'Субъект территории', 'territorial_region__territorial_subject'),
            ('region',   'Регион территории',  'territorial_region'),
        ],
        'Area': [
            ('subject',   'Субъект территории', 'territory__territorial_region__territorial_subject'),
            ('region',    'Регион территории',  'territory__territorial_region'),
            ('territory', 'Территория',         'territory'),
        ],
        'Building': [
            ('subject',   'Субъект территории', 'area__territory__territorial_region__territorial_subject'),
            ('region',    'Регион территории',  'area__territory__territorial_region'),
            ('territory', 'Территория',         'area__territory'),
            ('area',      'Площадка',           'area'),
        ],
        'Room': [
            ('subject',   'Субъект территории', 'building__area__territory__territorial_region__territorial_subject'),
            ('region',    'Регион территории',  'building__area__territory__territorial_region'),
            ('territory', 'Территория',         'building__area__territory'),
            ('area',      'Площадка',           'building__area'),
            ('building',  'Здание',             'building'),
        ],
        'TelecomBox': [
            ('subject',   'Субъект территории', 'room__building__area__territory__territorial_region__territorial_subject'),
            ('region',    'Регион территории',  'room__building__area__territory__territorial_region'),
            ('territory', 'Территория',         'room__building__area__territory'),
            ('area',      'Площадка',           'room__building__area'),
            ('building',  'Здание',             'room__building'),
            ('room',      'Помещение',          'room'),
        ],
    }

    # Соответствие ключа фильтра → модель (для заполнения options)
    FILTER_MODELS = {
        'region':    'TerritorialRegion',
        'territory': 'Territory',
        'area':      'Area',
        'building':  'Building',
        'room':      'Room',
    }

    def get_queryset(self):
        qs = super().get_queryset()

        # select_related
        chain = self.SELECT_RELATED_MAP.get(self.model.__name__, ())
        if chain:
            qs = qs.select_related(*chain)

        # --- Фильтр по уровню ---
        field_key = self.request.GET.get('filter_field', '').strip()
        value     = self.request.GET.get('filter_value', '').strip()

        allowed = {key: lookup for key, _label, lookup in
                   self.FILTERS_MAP.get(self.model.__name__, [])}

        if field_key in allowed and value:
            try:
                value_int = int(value)
            except ValueError:
                value_int = None

            if value_int is not None:
                qs = qs.filter(**{f'{allowed[field_key]}__id': value_int})

        # --- Только активные ---
        if self.request.GET.get('active_only') == '1':
            qs = qs.filter(is_active=True)

        # --- Сортировка ---
        order = self.CHAIN_ORDER.get(self.model.__name__, ['name'])
        return qs.order_by(*order)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        prefix = self.url_prefix
        if not prefix:
            raise ValueError(f'{self.__class__.__name__}: не задан url_prefix')

        context['model_name'] = self.model._meta.verbose_name_plural
        context['create_url'] = f'app_dictionary:{prefix}_create'
        context['update_url'] = f'app_dictionary:{prefix}_update'
        context['delete_url'] = f'app_dictionary:{prefix}_delete'
        context['list_url']   = f'app_dictionary:{prefix}_list'
        context['active_only'] = self.request.GET.get('active_only') == '1'

        # ---------------- Фильтры ----------------
        from .models import (
            TerritorialSubject, TerritorialRegion, Territory,
            Area, Building, Room,
        )
        MODELS = {
            'subject':   TerritorialSubject,
            'region':    TerritorialRegion,
            'territory': Territory,
            'area':      Area,
            'building':  Building,
            'room':      Room,
        }

        filter_field = self.request.GET.get('filter_field', '')
        filter_value = self.request.GET.get('filter_value', '')

        filter_options = []          # [(key, label), ...] — для первого select
        value_options  = []          # [(id, name), ...]  — для второго select

        for key, label, _lookup in self.FILTERS_MAP.get(self.model.__name__, []):
            filter_options.append((key, label))

            # Если это выбранный фильтр — наполняем values
            if key == filter_field:
                model_cls = MODELS.get(key)
                if model_cls is not None:
                    value_options = list(
                        model_cls.objects.filter(is_active=True)
                        .order_by('name')
                        .values_list('id', 'name')
                    )

        context['filter_options'] = filter_options
        context['filter_field']   = filter_field
        context['filter_value']   = filter_value
        context['value_options']  = value_options

        # --- Собираем строку query-параметров без page (для пагинации) ---
        params = self.request.GET.copy()
        params.pop('page', None)
        context['querystring'] = params.urlencode()
        context['current_model'] = self.model._meta.model_name

        return context


class DictionaryCreateView(DictionaryPrefixMixin, LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    permission_required = 'app_dictionary.can_edit_dictionaries'
    raise_exception = True
    template_name = 'dictionary_form.html'

    def get_success_url(self):
        return reverse_lazy(f'app_dictionary:{self.url_prefix}_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, 'Запись успешно создана')
        return response


class DictionaryUpdateView(DictionaryPrefixMixin, LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    permission_required = 'app_dictionary.can_edit_dictionaries'
    raise_exception = True
    template_name = 'dictionary_form.html'

    def get_success_url(self):
        return reverse_lazy(f'app_dictionary:{self.url_prefix}_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, 'Запись успешно обновлена')
        return response


class DictionaryDeleteView(DictionaryPrefixMixin, LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    permission_required = 'app_dictionary.can_edit_dictionaries'
    raise_exception = True
    template_name = 'dictionary_confirm_delete.html'

    def get_success_url(self):
        return reverse_lazy(f'app_dictionary:{self.url_prefix}_list')

    def delete(self, request, *args, **kwargs):
        response = super().delete(request, *args, **kwargs)
        messages.success(request, 'Запись успешно удалена')
        return response


# ===================================================================
# Справочник: TerritorialSubject
# ===================================================================
class TerritorialSubjectListView(DictionaryListView):
    model = TerritorialSubject
    template_name = 'dictionary_list.html'
    context_object_name = 'items'
    url_prefix = 'territorial_subject'


class TerritorialSubjectCreateView(DictionaryCreateView):
    model = TerritorialSubject
    form_class = TerritorialSubjectForm
    url_prefix = 'territorial_subject'


class TerritorialSubjectUpdateView(DictionaryUpdateView):
    model = TerritorialSubject
    form_class = TerritorialSubjectForm
    url_prefix = 'territorial_subject'


class TerritorialSubjectDeleteView(DictionaryDeleteView):
    model = TerritorialSubject
    url_prefix = 'territorial_subject'


# ===================================================================
# Справочник: TerritorialRegion
# ===================================================================
class TerritorialRegionListView(DictionaryListView):
    model = TerritorialRegion
    context_object_name = 'items'
    url_prefix = 'territorial_region'


class TerritorialRegionCreateView(DictionaryCreateView):
    model = TerritorialRegion
    form_class = TerritorialRegionForm
    url_prefix = 'territorial_region'


class TerritorialRegionUpdateView(DictionaryUpdateView):
    model = TerritorialRegion
    form_class = TerritorialRegionForm
    url_prefix = 'territorial_region'


class TerritorialRegionDeleteView(DictionaryDeleteView):
    model = TerritorialRegion
    url_prefix = 'territorial_region'


# ===================================================================
# Справочник: Territory
# ===================================================================
class TerritoryListView(DictionaryListView):
    model = Territory
    context_object_name = 'items'
    url_prefix = 'territory'


class TerritoryCreateView(DictionaryCreateView):
    model = Territory
    form_class = TerritoryForm
    url_prefix = 'territory'


class TerritoryUpdateView(DictionaryUpdateView):
    model = Territory
    form_class = TerritoryForm
    url_prefix = 'territory'


class TerritoryDeleteView(DictionaryDeleteView):
    model = Territory
    url_prefix = 'territory'


# ===================================================================
# Справочник: Area
# ===================================================================
class AreaListView(DictionaryListView):
    model = Area
    context_object_name = 'items'
    url_prefix = 'area'


class AreaCreateView(DictionaryCreateView):
    model = Area
    form_class = AreaForm
    url_prefix = 'area'


class AreaUpdateView(DictionaryUpdateView):
    model = Area
    form_class = AreaForm
    url_prefix = 'area'


class AreaDeleteView(DictionaryDeleteView):
    model = Area
    url_prefix = 'area'


# ===================================================================
# Справочник: Building
# ===================================================================
class BuildingListView(DictionaryListView):
    model = Building
    context_object_name = 'items'
    url_prefix = 'building'


class BuildingCreateView(DictionaryCreateView):
    model = Building
    form_class = BuildingForm
    url_prefix = 'building'


class BuildingUpdateView(DictionaryUpdateView):
    model = Building
    form_class = BuildingForm
    url_prefix = 'building'


class BuildingDeleteView(DictionaryDeleteView):
    model = Building
    url_prefix = 'building'


# ===================================================================
# Справочник: Room
# ===================================================================
class RoomListView(DictionaryListView):
    model = Room
    context_object_name = 'items'
    url_prefix = 'room'


class RoomCreateView(DictionaryCreateView):
    model = Room
    form_class = RoomForm
    url_prefix = 'room'


class RoomUpdateView(DictionaryUpdateView):
    model = Room
    form_class = RoomForm
    url_prefix = 'room'


class RoomDeleteView(DictionaryDeleteView):
    model = Room
    url_prefix = 'room'


# ===================================================================
# Справочник: TelecomBox
# ===================================================================
class TelecomBoxListView(DictionaryListView):
    model = TelecomBox
    context_object_name = 'items'
    url_prefix = 'telecom_box'


class TelecomBoxCreateView(DictionaryCreateView):
    model = TelecomBox
    form_class = TelecomBoxForm
    url_prefix = 'telecom_box'


class TelecomBoxUpdateView(DictionaryUpdateView):
    model = TelecomBox
    form_class = TelecomBoxForm
    url_prefix = 'telecom_box'


class TelecomBoxDeleteView(DictionaryDeleteView):
    model = TelecomBox
    url_prefix = 'telecom_box'


from django.views.generic import ListView
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from .models import TerritorialSubject


class DictionaryTreeView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    """Дерево справочников: Субъект → Регион → ... → ТК-шкаф."""
    permission_required = 'app_dictionary.can_edit_dictionaries'
    raise_exception = True
    template_name = 'dictionary_tree.html'
    context_object_name = 'subjects'
    paginate_by = None  # дерево пагинировать нельзя, иначе рушится иерархия

    def get_queryset(self):
        qs = (
            TerritorialSubject.objects
            .prefetch_related(
                'regions__territories__areas__buildings__rooms__telecom_boxs',
            )
            .order_by('name')
        )
        if self.request.GET.get('active_only') == '1':
            qs = qs.filter(is_active=True)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['model_name'] = 'Дерево справочников'
        context['active_only'] = self.request.GET.get('active_only') == '1'
        return context


class CountryListView(DictionaryListView):
    model = Country
    context_object_name = 'items'
    url_prefix = 'country'

    def get_queryset(self):
        qs = super().get_queryset()
        name = self.request.GET.get('name', '').strip()
        if name:
            qs = qs.filter(name__icontains=name)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_country'] = self.request.GET.get('country', '')
        return ctx


class CountryCreateView(DictionaryCreateView):
    model = Country
    form_class = CountryForm
    url_prefix = 'country'


class CountryUpdateView(DictionaryUpdateView):
    model = Country
    form_class = CountryForm
    url_prefix = 'country'


class CountryDeleteView(DictionaryDeleteView):
    model = Country
    url_prefix = 'country'


class ManufacturerListView(DictionaryListView):
    model = Manufacturer
    context_object_name = 'items'
    url_prefix = 'manufacturer'

    def get_queryset(self):
        qs = super().get_queryset()
        country = self.request.GET.get('country', '').strip()
        if country:
            qs = qs.filter(country__pk=country)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['country_choices'] = (
            Country.objects
            .exclude(name='')
            .order_by('name')
        )
        ctx['selected_country'] = self.request.GET.get('country', '')
        return ctx


class ManufacturerCreateView(DictionaryCreateView):
    model = Manufacturer
    form_class = ManufacturerForm
    url_prefix = 'manufacturer'


class ManufacturerUpdateView(DictionaryUpdateView):
    model = Manufacturer
    form_class = ManufacturerForm
    url_prefix = 'manufacturer'


class ManufacturerDeleteView(DictionaryDeleteView):
    model = Manufacturer
    url_prefix = 'manufacturer'


class TypeListView(DictionaryListView):
    model = Type
    context_object_name = 'items'
    url_prefix = 'type'

    def get_queryset(self):
        qs = super().get_queryset()
        type_ = self.request.GET.get('type', '').strip()
        if type_:
            qs = qs.filter(name__iexact=type_)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_type'] = self.request.GET.get('type', '')
        return ctx


class TypeCreateView(DictionaryCreateView):
    model = Type
    form_class = TypeForm
    url_prefix = 'type'


class TypeUpdateView(DictionaryUpdateView):
    model = Type
    form_class = TypeForm
    url_prefix = 'type'


class TypeDeleteView(DictionaryDeleteView):
    model = Type
    url_prefix = 'type'


class EquipmentListView(DictionaryListView):
    model = Equipment
    context_object_name = 'items'
    url_prefix = 'equipment'

    def get_queryset(self):
        qs = super().get_queryset().select_related('type', 'vendor__country')
        type_id    = self.request.GET.get('type', '').strip()
        country_id = self.request.GET.get('country', '').strip()
        if type_id.isdigit():
            qs = qs.filter(type_id=int(type_id))
        if country_id.isdigit():
            qs = qs.filter(vendor__country_id=int(country_id))
        return qs.order_by('type__name', 'vendor__name', 'name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['type_choices'] = (
            Type.objects.filter(is_active=True)
            .values_list('id', 'name')
            .order_by('name')
        )
        ctx['selected_type'] = self.request.GET.get('type', '')
        ctx['country_choices'] = (
            Country.objects.filter(is_active=True)
            .values_list('id', 'name')
            .order_by('name')
        )
        ctx['selected_country'] = self.request.GET.get('country', '')
        return ctx


class EquipmentCreateView(DictionaryCreateView):
    model = Equipment
    form_class = EquipmentForm
    url_prefix = 'equipment'


class EquipmentUpdateView(DictionaryUpdateView):
    model = Equipment
    form_class = EquipmentForm
    url_prefix = 'equipment'


class EquipmentDeleteView(DictionaryDeleteView):
    model = Equipment
    url_prefix = 'equipment'


class StatusListView(DictionaryListView):
    model = Status
    context_object_name = 'items'
    url_prefix = 'status'

    def get_queryset(self):
        qs = super().get_queryset()
        name = self.request.GET.get('name', '').strip()
        if name:
            qs = qs.filter(name__icontains=name)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_status'] = self.request.GET.get('status', '')
        return ctx


class StatusCreateView(DictionaryCreateView):
    model = Status
    form_class = StatusForm
    url_prefix = 'status'


class StatusUpdateView(DictionaryUpdateView):
    model = Status
    form_class = StatusForm
    url_prefix = 'status'


class StatusDeleteView(DictionaryDeleteView):
    model = Status
    url_prefix = 'status'


class ServiceListView(DictionaryListView):
    model = Service
    context_object_name = 'items'
    url_prefix = 'service'

    def get_queryset(self):
        qs = super().get_queryset()
        name = self.request.GET.get('name', '').strip()
        if name:
            qs = qs.filter(name__icontains=name)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_service'] = self.request.GET.get('service', '')
        return ctx


class ServiceCreateView(DictionaryCreateView):
    model = Service
    form_class = ServiceForm
    url_prefix = 'service'


class ServiceUpdateView(DictionaryUpdateView):
    model = Service
    form_class = ServiceForm
    url_prefix = 'service'


class ServiceDeleteView(DictionaryDeleteView):
    model = Service
    url_prefix = 'service'


class ServiceViolationListView(DictionaryListView):
    model = ServiceViolation
    context_object_name = 'items'
    url_prefix = 'service_violation'

    def get_queryset(self):
        qs = super().get_queryset()
        name = self.request.GET.get('name', '').strip()
        if name:
            qs = qs.filter(name__icontains=name)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_service_violation'] = self.request.GET.get('service_violation', '')
        return ctx


class ServiceViolationCreateView(DictionaryCreateView):
    model = ServiceViolation
    form_class = ServiceViolationForm
    url_prefix = 'service_violation'


class ServiceViolationUpdateView(DictionaryUpdateView):
    model = ServiceViolation
    form_class = ServiceViolationForm
    url_prefix = 'service_violation'


class ServiceViolationDeleteView(DictionaryDeleteView):
    model = ServiceViolation
    url_prefix = 'service_violation'


class WorkTypeListView(DictionaryListView):
    model = WorkType
    context_object_name = 'items'
    url_prefix = 'work_type'

    def get_queryset(self):
        qs = super().get_queryset()
        name = self.request.GET.get('name', '').strip()
        if name:
            qs = qs.filter(name__icontains=name)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_work_type'] = self.request.GET.get('work_type', '')
        return ctx


class WorkTypeCreateView(DictionaryCreateView):
    model = WorkType
    form_class = WorkTypeForm
    url_prefix = 'work_type'


class WorkTypeUpdateView(DictionaryUpdateView):
    model = WorkType
    form_class = WorkTypeForm
    url_prefix = 'work_type'


class WorkTypeDeleteView(DictionaryDeleteView):
    model = WorkType
    url_prefix = 'work_type'


class DivisionCompanyListView(DictionaryListView):
    model = DivisionCompany
    context_object_name = 'items'
    url_prefix = 'division_company'

    def get_queryset(self):
        qs = super().get_queryset()
        name = self.request.GET.get('name', '').strip()
        if name:
            qs = qs.filter(name__icontains=name)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_division_company'] = self.request.GET.get('division_company', '')
        return ctx


class DivisionCompanyCreateView(DictionaryCreateView):
    model = DivisionCompany
    form_class = DivisionCompanyForm
    url_prefix = 'division_company'


class DivisionCompanyUpdateView(DictionaryUpdateView):
    model = DivisionCompany
    form_class = DivisionCompanyForm
    url_prefix = 'division_company'


class DivisionCompanyDeleteView(DictionaryDeleteView):
    model = DivisionCompany
    url_prefix = 'division_company'


class DivisionUSListView(DictionaryListView):
    model = DivisionUS
    context_object_name = 'items'
    url_prefix = 'division_us'

    def get_queryset(self):
        qs = super().get_queryset()
        name = self.request.GET.get('name', '').strip()
        if name:
            qs = qs.filter(name__icontains=name)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_division_us'] = self.request.GET.get('division_us', '')
        return ctx


class DivisionUSCreateView(DictionaryCreateView):
    model = DivisionUS
    form_class = DivisionUSForm
    url_prefix = 'division_us'


class DivisionUSUpdateView(DictionaryUpdateView):
    model = DivisionUS
    form_class = DivisionUSForm
    url_prefix = 'division_us'


class DivisionUSDeleteView(DictionaryDeleteView):
    model = DivisionUS
    url_prefix = 'division_us'


class PartnerListView(DictionaryListView):
    model = Partner
    context_object_name = 'items'
    url_prefix = 'partner'

    def get_queryset(self):
        qs = super().get_queryset()
        name = self.request.GET.get('name', '').strip()
        if name:
            qs = qs.filter(name__icontains=name)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_partner'] = self.request.GET.get('partner', '')
        return ctx


class PartnerCreateView(DictionaryCreateView):
    model = Partner
    form_class = PartnerForm
    url_prefix = 'partner'


class PartnerUpdateView(DictionaryUpdateView):
    model = Partner
    form_class = PartnerForm
    url_prefix = 'partner'


class PartnerDeleteView(DictionaryDeleteView):
    model = Partner
    url_prefix = 'partner'


class RoleListView(DictionaryListView):
    model = Role
    context_object_name = 'items'
    url_prefix = 'role'

    def get_queryset(self):
        qs = super().get_queryset()
        name = self.request.GET.get('name', '').strip()
        if name:
            qs = qs.filter(name__icontains=name)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_role'] = self.request.GET.get('role', '')
        return ctx


class RoleCreateView(DictionaryCreateView):
    model = Role
    form_class = RoleForm
    url_prefix = 'role'


class RoleUpdateView(DictionaryUpdateView):
    model = Role
    form_class = RoleForm
    url_prefix = 'role'


class RoleDeleteView(DictionaryDeleteView):
    model = Role
    url_prefix = 'role'


class PostUserListView(DictionaryListView):
    model = PostUser
    context_object_name = 'items'
    url_prefix = 'post_user'

    def get_queryset(self):
        qs = super().get_queryset()
        name = self.request.GET.get('name', '').strip()
        if name:
            qs = qs.filter(name__icontains=name)
        return qs.order_by('name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['selected_post_user'] = self.request.GET.get('post_user', '')
        return ctx


class PostUserCreateView(DictionaryCreateView):
    model = PostUser
    form_class = PostUserForm
    url_prefix = 'post_user'


class PostUserUpdateView(DictionaryUpdateView):
    model = PostUser
    form_class = PostUserForm
    url_prefix = 'post_user'


class PostUserDeleteView(DictionaryDeleteView):
    model = PostUser
    url_prefix = 'post_user'


class UserDictionaryListView(DictionaryListView):
    model = UserDictionary
    context_object_name = 'items'
    url_prefix = 'user_dictionary'

    def get_queryset(self):
        qs = super().get_queryset().select_related('role', 'division', 'post')
        role_id    = self.request.GET.get('role', '').strip()
        division_id = self.request.GET.get('division', '').strip()
        if role_id.isdigit():
            qs = qs.filter(role_id=int(role_id))
        if division_id.isdigit():
            qs = qs.filter(division_id=int(division_id))
        return qs.order_by('role__name', 'division__name', 'name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['role_choices'] = (
            Role.objects.filter(is_active=True)
            .values_list('id', 'name')
            .order_by('name')
        )
        ctx['selected_role'] = self.request.GET.get('role', '')
        ctx['division_choices'] = (
            DivisionUS.objects.filter(is_active=True)
            .values_list('id', 'name')
            .order_by('name')
        )
        ctx['selected_division'] = self.request.GET.get('division', '')
        return ctx


class UserDictionaryCreateView(DictionaryCreateView):
    model = UserDictionary
    form_class = UserDictionaryForm
    url_prefix = 'user_dictionary'


class UserDictionaryUpdateView(DictionaryUpdateView):
    model = UserDictionary
    form_class = UserDictionaryForm
    url_prefix = 'user_dictionary'


class UserDictionaryDeleteView(DictionaryDeleteView):
    model = UserDictionary
    url_prefix = 'user_dictionary'


# ===== PortType =====
class PortTypeListView(DictionaryListView):
    model = PortType
    context_object_name = 'items'
    url_prefix = 'port_type'

class PortTypeCreateView(DictionaryCreateView):
    model = PortType
    form_class = PortTypeForm
    url_prefix = 'port_type'

class PortTypeUpdateView(DictionaryUpdateView):
    model = PortType
    form_class = PortTypeForm
    url_prefix = 'port_type'

class PortTypeDeleteView(DictionaryDeleteView):
    model = PortType
    url_prefix = 'port_type'


# ===== PowerVoltage =====
class PowerVoltageListView(DictionaryListView):
    model = PowerVoltage
    context_object_name = 'items'
    url_prefix = 'power_voltage'

class PowerVoltageCreateView(DictionaryCreateView):
    model = PowerVoltage
    form_class = PowerVoltageForm
    url_prefix = 'power_voltage'

class PowerVoltageUpdateView(DictionaryUpdateView):
    model = PowerVoltage
    form_class = PowerVoltageForm
    url_prefix = 'power_voltage'

class PowerVoltageDeleteView(DictionaryDeleteView):
    model = PowerVoltage
    url_prefix = 'power_voltage'


# ===== EquipmentModification =====
class EquipmentModificationListView(DictionaryListView):
    model = EquipmentModification
    context_object_name = 'items'
    url_prefix = 'equipment_modification'

    def get_queryset(self):
        qs = super().get_queryset().select_related('equipment')
        equipment_id = self.request.GET.get('equipment', '').strip()
        if equipment_id.isdigit():
            qs = qs.filter(equipment_id=int(equipment_id))
        return qs.order_by('equipment__name', 'name')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['equipment_choices'] = (
            Equipment.objects.filter(is_active=True)
            .values_list('id', 'name')
            .order_by('name')
        )
        ctx['selected_equipment'] = self.request.GET.get('equipment', '')
        return ctx

class EquipmentModificationCreateView(DictionaryCreateView):
    model = EquipmentModification
    form_class = EquipmentModificationForm
    url_prefix = 'equipment_modification'

class EquipmentModificationUpdateView(DictionaryUpdateView):
    model = EquipmentModification
    form_class = EquipmentModificationForm
    url_prefix = 'equipment_modification'

class EquipmentModificationDeleteView(DictionaryDeleteView):
    model = EquipmentModification
    url_prefix = 'equipment_modification'


# ===== LocationType =====
class LocationTypeListView(DictionaryListView):
    model = LocationType
    context_object_name = 'items'
    url_prefix = 'location_type'

class LocationTypeCreateView(DictionaryCreateView):
    model = LocationType
    form_class = LocationTypeForm
    url_prefix = 'location_type'

class LocationTypeUpdateView(DictionaryUpdateView):
    model = LocationType
    form_class = LocationTypeForm
    url_prefix = 'location_type'

class LocationTypeDeleteView(DictionaryDeleteView):
    model = LocationType
    url_prefix = 'location_type'
