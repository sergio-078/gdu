import io

from django.apps import apps
from django.http import JsonResponse
# import json
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db import transaction
from django.db.models import Count, Q, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import (
    CreateView, DeleteView, DetailView, ListView, UpdateView,
)

from app_dictionary.models import (
    TerritorialSubject, TelecomBox, Room, Building, Area, Territory,
    TerritorialRegion, LocationType, Type, Manufacturer, DivisionCompany, DivisionUS, Partner,
)
from app_dictionary.views import DictionaryPrefixMixin

from .forms import (
    SwitchForm, EquipmentPortFormSet, PowerSupplyUnitFormSet, MoveEquipmentForm, RouterForm,
)
from .models import EquipmentItem, Switch, EquipmentPort, PowerSupplyUnit, MovementHistory, Router


PERM = 'app_dictionary.can_edit_dictionaries'


# ===================================================================
# Главная страница app_units: дерево + карточка/список
# ===================================================================

class UnitsTreeView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = PERM
    raise_exception = True
    template_name = 'units_tree.html'

    # ------------------------------------------------------------------
    # Карта узлов
    # ------------------------------------------------------------------
    MODEL_MAP = {
        'subject':   (TerritorialSubject,  'Субъект территории'),
        'region':    (TerritorialRegion,   'Регион территории'),
        'territory': (Territory,           'Территория'),
        'area':      (Area,                'Площадка'),
        'building':  (Building,            'Здание'),
        'room':      (Room,                'Помещение'),
        'box':       (TelecomBox,          'ТК-шкаф'),
    }

    # Для каждого типа узла — список (lookup-путь, фильтр-значение для _count/_items).
    # Покрывает все варианты привязки оборудования к узлу данного уровня:
    #   - напрямую (EquipmentItem.area / building / room / telecom_box),
    #   - через дочерние уровни (telecom_box__room__building__...).
    # Каждый элемент — (lookup-путь от EquipmentItem до узла, 'direct'|'via_parent').
    PATH_MAP = {
        'subject': [
            'telecom_box__room__building__area__territory__territorial_region__territorial_subject',
            'room__building__area__territory__territorial_region__territorial_subject',
            'building__area__territory__territorial_region__territorial_subject',
            'area__territory__territorial_region__territorial_subject',
        ],
        'region': [
            'telecom_box__room__building__area__territory__territorial_region',
            'room__building__area__territory__territorial_region',
            'building__area__territory__territorial_region',
            'area__territory__territorial_region',
        ],
        'territory': [
            'telecom_box__room__building__area__territory',
            'room__building__area__territory',
            'building__area__territory',
            'area__territory',
        ],
        'area': [
            'area',
            'building__area',
            'room__building__area',
            'telecom_box__room__building__area',
        ],
        'building': [
            'building',
            'room__building',
            'telecom_box__room__building',
        ],
        'room': [
            'room',
            'telecom_box__room',
        ],
        'box': [
            'telecom_box',
        ],
    }

    # ------------------------------------------------------------------
    # GET
    # ------------------------------------------------------------------
    def get(self, request):
        active_only = request.GET.get('active_only') == '1'

        # «ГДН» — виртуальный корень дерева (наименование организации)
        root_count = EquipmentItem.objects.count()
        if active_only:
            root_count = EquipmentItem.objects.filter(is_active=True).count()

        subjects = (
            TerritorialSubject.objects
            .prefetch_related(
                Prefetch('regions', queryset=TerritorialRegion.objects.order_by('name')),
                'regions__territories',
                'regions__territories__areas',
                'regions__territories__areas__buildings',
                'regions__territories__areas__buildings__rooms',
                'regions__territories__areas__buildings__rooms__telecom_boxs',
            )
            .order_by('name')
        )

        counts = {
            'subject':   self._count_by_node('subject'),
            'region':    self._count_by_node('region'),
            'territory': self._count_by_node('territory'),
            'area':      self._count_by_node('area'),
            'building':  self._count_by_node('building'),
            'room':      self._count_by_node('room'),
            'box':       self._count_by_node('box'),
        }

        selected_type = request.GET.get('selected_type', '')
        selected_pk   = request.GET.get('selected_pk', '')
        selected_object = None
        selected_items  = None
        selected_label  = ''
        selected_fields = []
        selected_ancestors = set()

        if selected_type in self.MODEL_MAP and selected_pk.isdigit():
            model_cls, selected_label = self.MODEL_MAP[selected_type]
            selected_object = get_object_or_404(model_cls, pk=int(selected_pk))
            selected_items = self._items_in_object(
                selected_type, selected_object, active_only)

            for f in selected_object._meta.fields:
                value = getattr(selected_object, f.name, '')
                if f.is_relation and value is not None:
                    value = str(value)
                selected_fields.append({
                    'label': f.verbose_name,
                    'value': value if value not in (None, '') else '—',
                })

            # --- предки выбранного узла ---
            obj = selected_object
            if selected_type == 'box':
                selected_ancestors.add(('box', obj.pk))
                obj = obj.room
                selected_ancestors.add(('room', obj.pk))
            elif selected_type == 'room':
                selected_ancestors.add(('room', obj.pk))
            if selected_type in ('box', 'room'):
                obj = obj.building
                selected_ancestors.add(('building', obj.pk))
            if selected_type in ('box', 'room', 'building'):
                obj = obj.area
                selected_ancestors.add(('area', obj.pk))
            if selected_type in ('box', 'room', 'building', 'area'):
                obj = obj.territory
                selected_ancestors.add(('territory', obj.pk))
            if selected_type in ('box', 'room', 'building', 'area', 'territory'):
                obj = obj.territorial_region
                selected_ancestors.add(('region', obj.pk))
            if selected_type in ('box', 'room', 'building', 'area', 'territory', 'region'):
                obj = obj.territorial_subject
                selected_ancestors.add(('subject', obj.pk))

            # --- ручные ветки для верхних уровней ---
            if selected_type == 'region':
                selected_ancestors.add(('region', selected_object.pk))
                selected_ancestors.add(('subject', selected_object.territorial_subject_id))
            if selected_type == 'territory':
                selected_ancestors.add(('territory', selected_object.pk))
                selected_ancestors.add(('region', selected_object.territorial_region_id))
                selected_ancestors.add(('subject', selected_object.territorial_region.territorial_subject_id))
            if selected_type == 'area':
                selected_ancestors.add(('area', selected_object.pk))
                selected_ancestors.add(('territory', selected_object.territory_id))
                selected_ancestors.add(('region', selected_object.territory.territorial_region_id))
                selected_ancestors.add(('subject', selected_object.territory.territorial_region.territorial_subject_id))
            if selected_type == 'building':
                selected_ancestors.add(('building', selected_object.pk))
                selected_ancestors.add(('area', selected_object.area_id))
                selected_ancestors.add(('territory', selected_object.area.territory_id))
                selected_ancestors.add(('region', selected_object.area.territory.territorial_region_id))
                selected_ancestors.add(('subject', selected_object.area.territory.territorial_region.territorial_subject_id))
            if selected_type == 'subject':
                selected_ancestors.add(('subject', selected_object.pk))

        # --- строковая версия ---
        selected_ancestors_keys = {f'{t}:{pk}' for t, pk in selected_ancestors}

        # «ГДН» — корень: раскрываем, если что-то выбрано
        if selected_ancestors_keys:
            selected_ancestors_keys.add('root:gdn')

        context = {
            'root_name': 'ГДН',
            'root_count': root_count,
            'subjects': subjects,
            'counts': counts,
            'active_only': active_only,
            'selected_type': selected_type,
            'selected_pk': selected_pk,
            'selected_object': selected_object,
            'selected_fields': selected_fields,
            'selected_items': selected_items,
            'selected_label': selected_label,
            'selected_ancestors': selected_ancestors_keys,
            'selected_ancestors_list': list(selected_ancestors_keys),
        }
        return render(request, self.template_name, context)

    # ------------------------------------------------------------------
    # Подсчёт оборудования по узлам
    # ------------------------------------------------------------------
    def _count_by_node(self, node_type):
        """
        Возвращает dict {pk: count} — сколько единиц оборудования привязано
        к каждому узлу данного типа (учитывая все варианты привязки,
        с дедупликацией по EquipmentItem.id).
        """
        paths = self.PATH_MAP.get(node_type)
        if not paths:
            return {}

        buckets = {}   # node_id -> set(equipment_item_id)
        for path in paths:
            qs = (
                EquipmentItem.objects
                .filter(**{f'{path}__isnull': False})
                .values_list(f'{path}_id', 'id')
            )
            for node_id, eq_id in qs:
                if node_id is not None:
                    buckets.setdefault(node_id, set()).add(eq_id)

        return {node_id: len(ids) for node_id, ids in buckets.items()}

    # ------------------------------------------------------------------
    # Оборудование на выбранном объекте
    # ------------------------------------------------------------------
    def _items_in_object(self, selected_type, obj, active_only):
        paths = self.PATH_MAP.get(selected_type)
        if not paths:
            return EquipmentItem.objects.none()

        q = Q()
        for path in paths:
            q |= Q(**{f'{path}_id': obj.pk})

        qs = (
            EquipmentItem.objects
            .select_related(
                'equipment__type', 'equipment', 'manufacturer', 'location_type',
                'item_type',
            )
            .filter(q)
        )
        if active_only:
            qs = qs.filter(is_active=True)
        return qs.distinct().order_by('equipment__name', 'serial_number')


# ===================================================================
# Список оборудования (всех типов)
# ===================================================================

class EquipmentItemListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = PERM
    raise_exception = True
    template_name = 'equipment_list.html'
    context_object_name = 'items'
    paginate_by = 20

    def get_queryset(self):
        qs = (
            EquipmentItem.objects
            .select_related('equipment__type', 'equipment', 'manufacturer',
                            'location_type', 'telecom_box', 'room', 'building', 'area')
        )
        type_code = self.request.GET.get('type_code', '').strip()
        if type_code:
            qs = qs.filter(item_type__code=type_code)
        if self.request.GET.get('active_only') == '1':
            qs = qs.filter(is_active=True)
        return qs.order_by('equipment__type__name', 'equipment__name', 'serial_number')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['type_choices'] = Type.objects.filter(is_active=True).values_list('code', 'name')
        ctx['selected_type_code'] = self.request.GET.get('type_code', '')
        ctx['active_only'] = self.request.GET.get('active_only') == '1'
        # для кнопок «создать» по типам
        ctx['switch_available'] = Type.objects.filter(code='switch').exists()
        return ctx


# ===================================================================
# Карточка оборудования
# ===================================================================

class EquipmentItemDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    permission_required = PERM
    raise_exception = True
    model = EquipmentItem
    template_name = 'equipment_detail.html'
    context_object_name = 'item'

    def get_queryset(self):
        return (
            EquipmentItem.objects
            .select_related('equipment__type', 'equipment', 'manufacturer',
                            'location_type', 'telecom_box', 'room', 'building', 'area')
            .prefetch_related('ports__port_type', 'power_supplies__voltage', 'movements')
        )


# ===================================================================
# Создание / редактирование / удаление коммутатора
# ===================================================================

class SwitchCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    permission_required = PERM
    raise_exception = True
    model = Switch
    form_class = SwitchForm
    template_name = 'switch_form.html'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        copy_from = self.request.GET.get('copy_from')
        if copy_from and copy_from.isdigit():
            src = Switch.objects.filter(pk=int(copy_from)).first()
            if src:
                self._copy_source = src
                kwargs['initial'] = {
                    'equipment': src.equipment_id,
                    'modification': src.modification_id,
                    'inventory_number': src.inventory_number,
                    'serial_number': '',
                    'manufacture_date': src.manufacture_date,
                    'commissioning_date': src.commissioning_date,
                    'location_type': src.location_type_id,
                    'telecom_box': src.telecom_box_id,
                    'room': src.room_id,
                    'building': src.building_id,
                    'area': src.area_id,
                    'location_note': src.location_note,
                    'responsible_division_company': src.responsible_division_company_id,
                    'responsible_division_us': src.responsible_division_us_id,
                    'responsible_partner': src.responsible_partner_id,
                    'is_active': src.is_active,
                    'comment': src.comment,
                    'location_display': src.location_display,
                    'responsibility_display': src.responsibility_display,
                }
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['location_types'] = LocationType.objects.filter(is_active=True).order_by('name')
        if 'ports_formset' not in ctx:
            src = getattr(self, '_copy_source', None)
            if src:
                # начальные данные для формсетов — копии портов/БП исходного
                port_initial = [
                    {'port_type': p.port_type_id, 'number': p.number,
                     'is_used': False, 'comment': p.comment}
                    for p in src.ports.all()
                ]
                psu_initial = [
                    {'slot_number': psu.slot_number, 'voltage': psu.voltage_id,
                     'comment': psu.comment}
                    for psu in src.power_supplies.all()
                ]
                ctx['ports_formset'] = EquipmentPortFormSet(
                    instance=self.object, initial=port_initial,
                )
                ctx['psu_formset'] = PowerSupplyUnitFormSet(
                    instance=self.object, initial=psu_initial,
                )
            else:
                ctx['ports_formset'] = EquipmentPortFormSet(instance=self.object)
                ctx['psu_formset'] = PowerSupplyUnitFormSet(instance=self.object)
        return ctx

    def get(self, request, *args, **kwargs):
        copy_from = request.GET.get('copy_from')
        self._copy_source = None
        if copy_from and copy_from.isdigit():
            self._copy_source = Switch.objects.filter(pk=int(copy_from)).first()
        return super().get(request, *args, **kwargs)

    @transaction.atomic
    def form_valid(self, form):
        self.object = form.save()

        ports_formset = EquipmentPortFormSet(self.request.POST, instance=self.object)
        psu_formset = PowerSupplyUnitFormSet(self.request.POST, instance=self.object)

        if not (ports_formset.is_valid() and psu_formset.is_valid()):
            ctx = self.get_context_data(form=form)
            ctx['ports_formset'] = ports_formset
            ctx['psu_formset'] = psu_formset
            return self.render_to_response(ctx)

        ports_formset.save()
        psu_formset.save()
        EquipmentItem.objects.get(pk=self.object.pk).save()

        messages.success(self.request, 'Коммутатор добавлен.')
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse('app_units:equipment_detail', args=[self.object.pk])


class SwitchUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    permission_required = PERM
    raise_exception = True
    model = Switch
    form_class = SwitchForm
    template_name = 'switch_form.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['location_types'] = LocationType.objects.filter(is_active=True).order_by('name')
        if 'ports_formset' not in ctx:
            ctx['ports_formset'] = EquipmentPortFormSet(instance=self.object)
            ctx['psu_formset'] = PowerSupplyUnitFormSet(instance=self.object)
        return ctx

    @transaction.atomic
    def form_valid(self, form):
        self.object = form.save()

        ports_formset = EquipmentPortFormSet(self.request.POST, instance=self.object)
        psu_formset = PowerSupplyUnitFormSet(self.request.POST, instance=self.object)

        if not (ports_formset.is_valid() and psu_formset.is_valid()):
            ctx = self.get_context_data(form=form)
            ctx['ports_formset'] = ports_formset
            ctx['psu_formset'] = psu_formset
            return self.render_to_response(ctx)

        ports_formset.save()
        psu_formset.save()
        self.object.save()
        messages.success(self.request, 'Коммутатор обновлён.')
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse('app_units:equipment_detail', args=[self.object.pk])


class SwitchDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    permission_required = PERM
    raise_exception = True
    model = Switch
    template_name = 'switch_confirm_delete.html'

    def get_success_url(self):
        return reverse_lazy('app_units:equipment_list')


# ===================================================================
# Перемещение
# ===================================================================

class MoveEquipmentView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = PERM
    raise_exception = True
    template_name = 'equipment_move.html'

    def _context(self, item, form=None):
        ctx = {
            'item': item,
            'form': form or MoveEquipmentForm(equipment_item=item),
            'location_types': LocationType.objects.filter(is_active=True).order_by('name'),
        }
        return ctx

    def get(self, request, pk):
        item = get_object_or_404(EquipmentItem, pk=pk)
        return render(request, self.template_name, self._context(item))

    @transaction.atomic
    def post(self, request, pk):
        item = get_object_or_404(EquipmentItem, pk=pk)
        form = MoveEquipmentForm(request.POST, equipment_item=item)
        if not form.is_valid():
            return render(request, self.template_name, self._context(item, form))

        movement = form.save(commit=False)
        movement.equipment_item = item

        # --- запоминаем старое место ---
        movement.from_location_type = item.location_type
        movement.from_telecom_box = item.telecom_box
        movement.from_room = item.room
        movement.from_building = item.building
        movement.from_area = item.area
        movement.from_note = item.location_note
        movement.save()

        # --- обновляем текущее место ---
        item.location_type = movement.to_location_type
        item.telecom_box = movement.to_telecom_box
        item.room = movement.to_room
        item.building = movement.to_building
        item.area = movement.to_area
        item.location_note = movement.to_note
        item.save()

        messages.success(request, 'Оборудование перемещено.')
        return redirect('app_units:equipment_detail', pk=item.pk)


# ===================================================================
# История поля (аналог app_dictionary.FieldHistoryView)
# ===================================================================

class FieldHistoryView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = PERM
    raise_exception = True
    template_name = 'field_history.html'

    @property
    def MODELS(self):
        return {
            m._meta.model_name: m
            for m in apps.get_app_config('app_units').get_models()
            if hasattr(m, 'history')
        }

    FIELD_LABELS = {
        'name': 'Наименование',
        'serial_number': 'Серийный номер',
        'inventory_number': 'Инвентарный номер',
        'equipment': 'Модель оборудования',
        'manufacturer': 'Изготовитель',
        'modification': 'Модификация',
        'item_type': 'Тип оборудования',
        'location_type': 'Тип места установки',
        'manufacture_date': 'Дата изготовления',
        'commissioning_date': 'Дата ввода в эксплуатацию',
        'is_active': 'Активен',
        'comment': 'Примечание',
        'location_snapshot': 'Место установки',
        'responsibility_snapshot': 'Зона ответственности',
        'ports_snapshot': 'Порты',
        'power_supplies_snapshot': 'Блоки питания',
        'movements_snapshot': 'История перемещений',
    }

    def get(self, request, model_name, pk, field_name):
        model_class = self.MODELS.get(model_name)
        if not model_class:
            return render(request, self.template_name, {'error': 'Модель не найдена'})

        obj = get_object_or_404(model_class, pk=pk)
        value = self._get_field_value(obj, field_name)
        history_qs = obj.history.all()

        history = []
        for record in history_qs:
            if record.prev_record:
                old = self._get_field_value(record.prev_record, field_name)
                new = self._get_field_value(record, field_name)
                if old != new:
                    history.append({
                        'date': record.history_date,
                        'user': record.history_user,
                        'old': old,
                        'new': new,
                    })
            else:
                # первая запись (нет prev_record) — показываем как начальное значение
                history.append({
                    'date': record.history_date,
                    'user': record.history_user,
                    'old': '—',
                    'new': self._get_field_value(record, field_name),
                })

        return render(request, self.template_name, {
            'object': obj,
            'field_label': self.FIELD_LABELS.get(field_name, field_name),
            'current_value': value,
            'history': history,
        })

    @staticmethod
    def _get_field_value(obj, field_name):
        if field_name == 'equipment' and hasattr(obj, 'equipment'):
            return obj.equipment.name if obj.equipment else '—'
        if field_name == 'manufacturer' and hasattr(obj, 'manufacturer'):
            return obj.manufacturer.name if obj.manufacturer else '—'
        if field_name == 'modification' and hasattr(obj, 'modification'):
            return obj.modification.name if obj.modification else '—'
        if field_name == 'location_type' and hasattr(obj, 'location_type'):
            return obj.location_type.name if obj.location_type else '—'
        if field_name == 'item_type' and hasattr(obj, 'item_type'):
            return obj.item_type.name if obj.item_type else '—'
        if field_name in ('manufacture_date', 'commissioning_date'):
            val = getattr(obj, field_name, None)
            if val is None:
                return '—'
            try:
                from .constants import is_unknown_date
                if is_unknown_date(val):
                    return '— не указана —'
                return val.strftime('%d.%m.%Y')
            except Exception:
                return str(val)
        if field_name == 'is_active':
            return 'Да' if getattr(obj, 'is_active', None) else 'Нет'
        val = getattr(obj, field_name, '—')
        if val in (None, ''):
            return '—'
        return val


# ===================================================================
# AJAX: модификации по модели оборудования
# ===================================================================

class ModificationsByEquipmentView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = PERM
    raise_exception = True

    def get(self, request):
        equipment_id = request.GET.get('equipment', '')
        if not equipment_id.isdigit():
            return JsonResponse([], safe=False)
        from app_dictionary.models import EquipmentModification
        qs = (
            EquipmentModification.objects
            .filter(equipment_id=int(equipment_id), is_active=True)
            .order_by('name')
            .values('id', 'name')
        )
        return JsonResponse(list(qs), safe=False)


# ===================================================================
# AJAX: дерево объектов для выбора места установки
# ===================================================================

class LocationTreeView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = PERM
    raise_exception = True

    def get(self, request):
        active_only = request.GET.get('active_only') == '1'

        from app_dictionary.models import LocationType

        # Соответствие «тип узла → LocationType» (по имени, с fallback на первый активный)
        def _lt(name):
            return (
                LocationType.objects.filter(is_active=True, name__iexact=name).first()
                or LocationType.objects.filter(is_active=True).first()
            )

        lt_box      = _lt('ТК-шкаф')
        lt_room     = _lt('Помещение')
        lt_building = _lt('Здание')
        lt_area     = _lt('Площадка')

        lt_id = {
            'box':      lt_box.pk      if lt_box      else None,
            'room':     lt_room.pk     if lt_room     else None,
            'building': lt_building.pk if lt_building else None,
            'area':     lt_area.pk     if lt_area     else None,
        }

        subjects_qs = (
            TerritorialSubject.objects
            .prefetch_related(
                'regions__territories__areas__buildings__rooms__telecom_boxs'
            )
            .order_by('name')
        )
        if active_only:
            subjects_qs = subjects_qs.filter(is_active=True)

        def build_subject(s, prefix=''):
            p = f'{prefix} / {s.name}' if prefix else s.name
            return {
                'type': 'subject', 'pk': s.pk, 'name': s.name, 'path': p,
                'is_active': s.is_active,
                'children': [
                    build_region(r, p) for r in s.regions.all()
                    if not active_only or r.is_active
                ],
            }

        def build_region(r, prefix):
            p = f'{prefix} / {r.name}'
            return {
                'type': 'region', 'pk': r.pk, 'name': r.name, 'path': p,
                'is_active': r.is_active,
                'children': [
                    build_territory(t, p) for t in r.territories.all()
                    if not active_only or t.is_active
                ],
            }

        def build_territory(t, prefix):
            p = f'{prefix} / {t.name}'
            return {
                'type': 'territory', 'pk': t.pk, 'name': t.name, 'path': p,
                'is_active': t.is_active,
                'children': [
                    build_area(a, p) for a in t.areas.all()
                    if not active_only or a.is_active
                ],
            }

        def build_area(a, prefix):
            p = f'{prefix} / {a.name}'
            return {
                'type': 'area', 'pk': a.pk, 'name': a.name, 'path': p,
                'is_active': a.is_active,
                'location_type_id': lt_id['area'],
                'children': [
                    build_building(b, p) for b in a.buildings.all()
                    if not active_only or b.is_active
                ],
            }

        def build_building(b, prefix):
            p = f'{prefix} / {b.name}'
            return {
                'type': 'building', 'pk': b.pk, 'name': b.name, 'path': p,
                'is_active': b.is_active,
                'location_type_id': lt_id['building'],
                'children': [
                    build_room(rm, p) for rm in b.rooms.all()
                    if not active_only or rm.is_active
                ],
            }

        def build_room(rm, prefix):
            p = f'{prefix} / {rm.name}'
            return {
                'type': 'room', 'pk': rm.pk, 'name': rm.name, 'path': p,
                'is_active': rm.is_active,
                'location_type_id': lt_id['room'],
                'children': [
                    {'type': 'box', 'pk': bx.pk, 'name': bx.name,
                     'path': f'{p} / {bx.name}',
                     'is_active': bx.is_active,
                     'location_type_id': lt_id['box'],
                     'children': []}
                    for bx in rm.telecom_boxs.all()
                    if not active_only or bx.is_active
                ],
            }

        tree = [build_subject(s) for s in subjects_qs]
        return JsonResponse(tree, safe=False)


# ===================================================================
# AJAX: варианты зоны ответственности
# ===================================================================

class ResponsibilityOptionsView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = PERM
    raise_exception = True

    def get(self, request):
        from app_dictionary.models import DivisionCompany, DivisionUS, Partner
        return JsonResponse({
            'division_company': list(
                DivisionCompany.objects.filter(is_active=True)
                .order_by('name').values('id', 'name')
            ),
            'division_us': list(
                DivisionUS.objects.filter(is_active=True)
                .order_by('name').values('id', 'name')
            ),
            'partner': list(
                Partner.objects.filter(is_active=True)
                .order_by('name').values('id', 'name')
            ),
        })


class SwitchListView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Список коммутаторов с фильтрами: производитель, зона ответственности, место."""
    permission_required = PERM
    raise_exception = True
    template_name = 'switch_list.html'

    def get(self, request):
        from django.core.paginator import Paginator

        qs = (
            Switch.objects
            .select_related(
                'equipment', 'modification', 'manufacturer', 'item_type',
                'location_type',
                'telecom_box', 'room', 'building', 'area',
                'responsible_division_company', 'responsible_division_us', 'responsible_partner',
            )
            .order_by('equipment__name', 'serial_number')
        )

        # --- Фильтры: производитель ---
        f_manufacturer = request.GET.get('manufacturer', '').strip()
        if f_manufacturer.isdigit():
            qs = qs.filter(manufacturer_id=int(f_manufacturer))

        # --- Фильтры: зона ответственности ---
        f_division_company = request.GET.get('responsible_division_company', '').strip()
        f_division_us = request.GET.get('responsible_division_us', '').strip()
        f_partner = request.GET.get('responsible_partner', '').strip()

        if f_division_company.isdigit():
            qs = qs.filter(responsible_division_company_id=int(f_division_company))
        if f_division_us.isdigit():
            qs = qs.filter(responsible_division_us_id=int(f_division_us))
        if f_partner.isdigit():
            qs = qs.filter(responsible_partner_id=int(f_partner))

        # --- Фильтры: место установки ---
        f_subject = request.GET.get('subject', '').strip()
        f_region = request.GET.get('region', '').strip()
        f_territory = request.GET.get('territory', '').strip()
        f_area = request.GET.get('area', '').strip()
        f_building = request.GET.get('building', '').strip()
        f_room = request.GET.get('room', '').strip()
        f_box = request.GET.get('box', '').strip()

        def _apply_place_filter(qs, param_value, model_paths):
            if not param_value.isdigit():
                return qs
            q = Q()
            for path in model_paths:
                q |= Q(**{f'{path}_id': int(param_value)})
            return qs.filter(q)

        qs = _apply_place_filter(qs, f_subject, [
            'telecom_box__room__building__area__territory__territorial_region__territorial_subject',
            'room__building__area__territory__territorial_region__territorial_subject',
            'building__area__territory__territorial_region__territorial_subject',
            'area__territory__territorial_region__territorial_subject',
        ])
        qs = _apply_place_filter(qs, f_region, [
            'telecom_box__room__building__area__territory__territorial_region',
            'room__building__area__territory__territorial_region',
            'building__area__territory__territorial_region',
            'area__territory__territorial_region',
        ])
        qs = _apply_place_filter(qs, f_territory, [
            'telecom_box__room__building__area__territory',
            'room__building__area__territory',
            'building__area__territory',
            'area__territory',
        ])
        qs = _apply_place_filter(qs, f_area, [
            'telecom_box__room__building__area',
            'room__building__area',
            'building__area',
            'area',
        ])
        qs = _apply_place_filter(qs, f_building, [
            'telecom_box__room__building',
            'room__building',
            'building',
        ])
        qs = _apply_place_filter(qs, f_room, [
            'telecom_box__room',
            'room',
        ])
        qs = _apply_place_filter(qs, f_box, ['telecom_box'])

        # --- Фильтр: только активные ---
        f_active = request.GET.get('active_only', '').strip()
        if f_active == '1':
            qs = qs.filter(is_active=True)

        # --- Селекты фильтров (с учётом выбранных родителей) ---
        def _choices(model, name_field='name'):
            return list(
                model.objects.filter(is_active=True).order_by(name_field)
                .values_list('id', name_field)
            )

        region_qs = TerritorialRegion.objects.filter(is_active=True).order_by('name')
        if f_subject.isdigit():
            region_qs = region_qs.filter(territorial_subject_id=int(f_subject))

        territory_qs = Territory.objects.filter(is_active=True).order_by('name')
        if f_region.isdigit():
            territory_qs = territory_qs.filter(territorial_region_id=int(f_region))

        area_qs = Area.objects.filter(is_active=True).order_by('name')
        if f_territory.isdigit():
            area_qs = area_qs.filter(territory_id=int(f_territory))

        building_qs = Building.objects.filter(is_active=True).order_by('name')
        if f_area.isdigit():
            building_qs = building_qs.filter(area_id=int(f_area))

        room_qs = Room.objects.filter(is_active=True).order_by('name')
        if f_building.isdigit():
            room_qs = room_qs.filter(building_id=int(f_building))

        box_qs = TelecomBox.objects.filter(is_active=True).order_by('name')
        if f_room.isdigit():
            box_qs = box_qs.filter(room_id=int(f_room))

        # --- Экспорт в Excel ---
        if request.GET.get('export') == '1':
            return self._export_xlsx(qs)

        # --- Пагинация ---
        paginator = Paginator(qs, 50)
        page_obj = paginator.get_page(request.GET.get('page') or 1)

        # --- Колонки таблицы ---
        column_defs = [
            ('name', 'Наименование'),
            ('serial_number', 'Серийный №'),
            ('inventory_number', 'Инвентарный №'),
            ('manufacturer', 'Производитель'),
            ('item_type', 'Тип оборудования'),
            ('location_type', 'Тип места установки'),
            ('location_display', 'Место установки'),
            ('responsibility', 'Зона ответственности'),
            ('manufacture_date', 'Дата изготовления'),
            ('commissioning_date', 'Дата ввода в эксплуатацию'),
            ('is_active', 'Активен'),
            ('comment', 'Примечание'),
        ]

        # --- Контекст ---
        context = {
            'items': page_obj.object_list,
            'page_obj': page_obj,
            'paginator': paginator,
            'total': paginator.count,
            'querystring': self._querystring(request),
            'column_defs': column_defs,

            'manufacturer_choices': _choices(Manufacturer),
            'division_company_choices': _choices(DivisionCompany),
            'division_us_choices': _choices(DivisionUS),
            'partner_choices': _choices(Partner),

            'subject_choices': _choices(TerritorialSubject),
            'region_choices': list(region_qs.values_list('id', 'name')),
            'territory_choices': list(territory_qs.values_list('id', 'name')),
            'area_choices': list(area_qs.values_list('id', 'name')),
            'building_choices': list(building_qs.values_list('id', 'name')),
            'room_choices': list(room_qs.values_list('id', 'name')),
            'box_choices': list(box_qs.values_list('id', 'name')),

            'selected': {
                'manufacturer': f_manufacturer,
                'responsible_division_company': f_division_company,
                'responsible_division_us': f_division_us,
                'responsible_partner': f_partner,
                'subject': f_subject,
                'region': f_region,
                'territory': f_territory,
                'area': f_area,
                'building': f_building,
                'room': f_room,
                'box': f_box,
                'active_only': f_active,
            },
        }
        return render(request, self.template_name, context)

    def _export_xlsx(self, qs):
        """Выгрузка всего отфильтрованного списка коммутаторов в .xlsx."""
        from openpyxl import Workbook
        from datetime import datetime
        from django.http import HttpResponse

        wb = Workbook()
        ws = wb.active
        ws.title = 'Коммутаторы'

        headers = [
            'Наименование',
            'Серийный №',
            'Инвентарный №',
            'Производитель',
            'Тип оборудования',
            'Тип места установки',
            'Место установки',
            'Зона ответственности',
            'Дата изготовления',
            'Дата ввода в эксплуатацию',
            'Активен',
            'Примечание',
        ]
        ws.append(headers)

        for item in qs:
            name = item.equipment.name if item.equipment else ''
            if item.modification_id:
                name = f'{name} — {item.modification.name}'
            ws.append([
                name,
                item.serial_number or '',
                item.inventory_number or '',
                str(item.manufacturer) if item.manufacturer_id else '',
                item.item_type.name if item.item_type_id else '',
                item.location_type.name if item.location_type_id else '',
                item.location_display,
                item.responsibility_display,
                item.manufacture_date_display,
                item.commissioning_date_display,
                'Да' if item.is_active else 'Нет',
                item.comment or '',
            ])

        # автоширина
        from openpyxl.utils import get_column_letter
        for col_idx in range(1, len(headers) + 1):
            max_len = len(headers[col_idx - 1])
            for row_idx in range(2, min(ws.max_row, 200) + 1):
                v = ws.cell(row=row_idx, column=col_idx).value
                if v is not None:
                    max_len = max(max_len, len(str(v)))
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 2, 60)

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)

        from urllib.parse import quote
        filename = f'коммутаторы_{datetime.now():%Y%m%d_%H-%M}.xlsx'
        response = HttpResponse(
            buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = (
            "attachment; filename=\"switches.xlsx\"; "
            f"filename*=UTF-8''{quote(filename)}"
        )
        return response

    @staticmethod
    def _querystring(request):
        params = request.GET.copy()
        params.pop('page', None)
        return params.urlencode()


# ===================================================================
# Маршрутизаторы
# ===================================================================

class RouterListView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Список маршрутизаторов с фильтрами — по аналогии со SwitchListView."""
    permission_required = PERM
    raise_exception = True
    template_name = 'router_list.html'

    def get(self, request):
        from django.core.paginator import Paginator

        qs = (
            Router.objects
            .select_related(
                'equipment', 'modification', 'manufacturer', 'item_type',
                'location_type',
                'telecom_box', 'room', 'building', 'area',
                'responsible_division_company', 'responsible_division_us', 'responsible_partner',
            )
            .order_by('equipment__name', 'serial_number')
        )

        # --- Фильтры: производитель ---
        f_manufacturer = request.GET.get('manufacturer', '').strip()
        if f_manufacturer.isdigit():
            qs = qs.filter(manufacturer_id=int(f_manufacturer))

        # --- Фильтры: зона ответственности ---
        f_division_company = request.GET.get('responsible_division_company', '').strip()
        f_division_us = request.GET.get('responsible_division_us', '').strip()
        f_partner = request.GET.get('responsible_partner', '').strip()

        if f_division_company.isdigit():
            qs = qs.filter(responsible_division_company_id=int(f_division_company))
        if f_division_us.isdigit():
            qs = qs.filter(responsible_division_us_id=int(f_division_us))
        if f_partner.isdigit():
            qs = qs.filter(responsible_partner_id=int(f_partner))

        # --- Фильтры: место установки ---
        f_subject = request.GET.get('subject', '').strip()
        f_region = request.GET.get('region', '').strip()
        f_territory = request.GET.get('territory', '').strip()
        f_area = request.GET.get('area', '').strip()
        f_building = request.GET.get('building', '').strip()
        f_room = request.GET.get('room', '').strip()
        f_box = request.GET.get('box', '').strip()

        def _apply_place_filter(qs, param_value, model_paths):
            if not param_value.isdigit():
                return qs
            q = Q()
            for path in model_paths:
                q |= Q(**{f'{path}_id': int(param_value)})
            return qs.filter(q)

        qs = _apply_place_filter(qs, f_subject, [
            'telecom_box__room__building__area__territory__territorial_region__territorial_subject',
            'room__building__area__territory__territorial_region__territorial_subject',
            'building__area__territory__territorial_region__territorial_subject',
            'area__territory__territorial_region__territorial_subject',
        ])
        qs = _apply_place_filter(qs, f_region, [
            'telecom_box__room__building__area__territory__territorial_region',
            'room__building__area__territory__territorial_region',
            'building__area__territory__territorial_region',
            'area__territory__territorial_region',
        ])
        qs = _apply_place_filter(qs, f_territory, [
            'telecom_box__room__building__area__territory',
            'room__building__area__territory',
            'building__area__territory',
            'area__territory',
        ])
        qs = _apply_place_filter(qs, f_area, [
            'telecom_box__room__building__area',
            'room__building__area',
            'building__area',
            'area',
        ])
        qs = _apply_place_filter(qs, f_building, [
            'telecom_box__room__building',
            'room__building',
            'building',
        ])
        qs = _apply_place_filter(qs, f_room, [
            'telecom_box__room',
            'room',
        ])
        qs = _apply_place_filter(qs, f_box, ['telecom_box'])

        # --- Фильтр: только активные ---
        f_active = request.GET.get('active_only', '').strip()
        if f_active == '1':
            qs = qs.filter(is_active=True)

        # --- Селекты фильтров (с учётом выбранных родителей) ---
        def _choices(model, name_field='name'):
            return list(
                model.objects.filter(is_active=True).order_by(name_field)
                .values_list('id', name_field)
            )

        region_qs = TerritorialRegion.objects.filter(is_active=True).order_by('name')
        if f_subject.isdigit():
            region_qs = region_qs.filter(territorial_subject_id=int(f_subject))

        territory_qs = Territory.objects.filter(is_active=True).order_by('name')
        if f_region.isdigit():
            territory_qs = territory_qs.filter(territorial_region_id=int(f_region))

        area_qs = Area.objects.filter(is_active=True).order_by('name')
        if f_territory.isdigit():
            area_qs = area_qs.filter(territory_id=int(f_territory))

        building_qs = Building.objects.filter(is_active=True).order_by('name')
        if f_area.isdigit():
            building_qs = building_qs.filter(area_id=int(f_area))

        room_qs = Room.objects.filter(is_active=True).order_by('name')
        if f_building.isdigit():
            room_qs = room_qs.filter(building_id=int(f_building))

        box_qs = TelecomBox.objects.filter(is_active=True).order_by('name')
        if f_room.isdigit():
            box_qs = box_qs.filter(room_id=int(f_room))

        # --- Экспорт в Excel ---
        if request.GET.get('export') == '1':
            return self._export_xlsx(qs)

        # --- Пагинация ---
        paginator = Paginator(qs, 50)
        page_obj = paginator.get_page(request.GET.get('page') or 1)

        column_defs = [
            ('name', 'Наименование'),
            ('serial_number', 'Серийный №'),
            ('inventory_number', 'Инвентарный №'),
            ('manufacturer', 'Производитель'),
            ('item_type', 'Тип оборудования'),
            ('location_type', 'Тип места установки'),
            ('location_display', 'Место установки'),
            ('responsibility', 'Зона ответственности'),
            ('manufacture_date', 'Дата изготовления'),
            ('commissioning_date', 'Дата ввода в эксплуатацию'),
            ('is_active', 'Активен'),
            ('comment', 'Примечание'),
        ]

        context = {
            'items': page_obj.object_list,
            'page_obj': page_obj,
            'paginator': paginator,
            'total': paginator.count,
            'querystring': self._querystring(request),
            'column_defs': column_defs,

            'manufacturer_choices': _choices(Manufacturer),
            'division_company_choices': _choices(DivisionCompany),
            'division_us_choices': _choices(DivisionUS),
            'partner_choices': _choices(Partner),

            'subject_choices': _choices(TerritorialSubject),
            'region_choices': list(region_qs.values_list('id', 'name')),
            'territory_choices': list(territory_qs.values_list('id', 'name')),
            'area_choices': list(area_qs.values_list('id', 'name')),
            'building_choices': list(building_qs.values_list('id', 'name')),
            'room_choices': list(room_qs.values_list('id', 'name')),
            'box_choices': list(box_qs.values_list('id', 'name')),

            'selected': {
                'manufacturer': f_manufacturer,
                'responsible_division_company': f_division_company,
                'responsible_division_us': f_division_us,
                'responsible_partner': f_partner,
                'subject': f_subject,
                'region': f_region,
                'territory': f_territory,
                'area': f_area,
                'building': f_building,
                'room': f_room,
                'box': f_box,
                'active_only': f_active,
            },
        }
        return render(request, self.template_name, context)

    def _export_xlsx(self, qs):
        from openpyxl import Workbook
        from datetime import datetime
        from django.http import HttpResponse
        from urllib.parse import quote

        wb = Workbook()
        ws = wb.active
        ws.title = 'Маршрутизаторы'

        headers = [
            'Наименование',
            'Серийный №',
            'Инвентарный №',
            'Производитель',
            'Тип оборудования',
            'Тип места установки',
            'Место установки',
            'Зона ответственности',
            'Дата изготовления',
            'Дата ввода в эксплуатацию',
            'Активен',
            'Примечание',
        ]
        ws.append(headers)

        for item in qs:
            name = item.equipment.name if item.equipment else ''
            if item.modification_id:
                name = f'{name} — {item.modification.name}'
            ws.append([
                name,
                item.serial_number or '',
                item.inventory_number or '',
                str(item.manufacturer) if item.manufacturer_id else '',
                item.item_type.name if item.item_type_id else '',
                item.location_type.name if item.location_type_id else '',
                item.location_display,
                item.responsibility_display,
                item.manufacture_date_display,
                item.commissioning_date_display,
                'Да' if item.is_active else 'Нет',
                item.comment or '',
            ])

        from openpyxl.utils import get_column_letter
        for col_idx in range(1, len(headers) + 1):
            max_len = len(headers[col_idx - 1])
            for row_idx in range(2, min(ws.max_row, 200) + 1):
                v = ws.cell(row=row_idx, column=col_idx).value
                if v is not None:
                    max_len = max(max_len, len(str(v)))
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 2, 60)

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)

        filename = f'маршрутизаторы_{datetime.now():%Y%m%d_%H-%M}.xlsx'
        response = HttpResponse(
            buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = (
            "attachment; filename=\"routers.xlsx\"; "
            f"filename*=UTF-8''{quote(filename)}"
        )
        return response

    @staticmethod
    def _querystring(request):
        params = request.GET.copy()
        params.pop('page', None)
        return params.urlencode()


class RouterCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    permission_required = PERM
    raise_exception = True
    model = Router
    form_class = RouterForm
    template_name = 'router_form.html'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        copy_from = self.request.GET.get('copy_from')
        if copy_from and copy_from.isdigit():
            src = Router.objects.filter(pk=int(copy_from)).first()
            if src:
                self._copy_source = src
                kwargs['initial'] = {
                    'equipment': src.equipment_id,
                    'modification': src.modification_id,
                    'inventory_number': src.inventory_number,
                    'serial_number': '',
                    'manufacture_date': src.manufacture_date,
                    'commissioning_date': src.commissioning_date,
                    'location_type': src.location_type_id,
                    'telecom_box': src.telecom_box_id,
                    'room': src.room_id,
                    'building': src.building_id,
                    'area': src.area_id,
                    'location_note': src.location_note,
                    'responsible_division_company': src.responsible_division_company_id,
                    'responsible_division_us': src.responsible_division_us_id,
                    'responsible_partner': src.responsible_partner_id,
                    'is_active': src.is_active,
                    'comment': src.comment,
                    'location_display': src.location_display,
                    'responsibility_display': src.responsibility_display,
                }
        return kwargs

    def get(self, request, *args, **kwargs):
        copy_from = request.GET.get('copy_from')
        self._copy_source = None
        if copy_from and copy_from.isdigit():
            self._copy_source = Router.objects.filter(pk=int(copy_from)).first()
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['location_types'] = LocationType.objects.filter(is_active=True).order_by('name')
        if 'ports_formset' not in ctx:
            ctx['ports_formset'] = EquipmentPortFormSet(instance=self.object)
            ctx['psu_formset'] = PowerSupplyUnitFormSet(instance=self.object)
        return ctx

    @transaction.atomic
    def form_valid(self, form):
        self.object = form.save()

        ports_formset = EquipmentPortFormSet(self.request.POST, instance=self.object)
        psu_formset = PowerSupplyUnitFormSet(self.request.POST, instance=self.object)

        if not (ports_formset.is_valid() and psu_formset.is_valid()):
            ctx = self.get_context_data(form=form)
            ctx['ports_formset'] = ports_formset
            ctx['psu_formset'] = psu_formset
            return self.render_to_response(ctx)

        ports_formset.save()
        psu_formset.save()
        EquipmentItem.objects.get(pk=self.object.pk).save()

        messages.success(self.request, 'Маршрутизатор добавлен.')
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse('app_units:equipment_detail', args=[self.object.pk])


class RouterUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    permission_required = PERM
    raise_exception = True
    model = Router
    form_class = RouterForm
    template_name = 'router_form.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['location_types'] = LocationType.objects.filter(is_active=True).order_by('name')
        if 'ports_formset' not in ctx:
            ctx['ports_formset'] = EquipmentPortFormSet(instance=self.object)
            ctx['psu_formset'] = PowerSupplyUnitFormSet(instance=self.object)
        return ctx

    @transaction.atomic
    def form_valid(self, form):
        self.object = form.save()

        ports_formset = EquipmentPortFormSet(self.request.POST, instance=self.object)
        psu_formset = PowerSupplyUnitFormSet(self.request.POST, instance=self.object)

        if not (ports_formset.is_valid() and psu_formset.is_valid()):
            ctx = self.get_context_data(form=form)
            ctx['ports_formset'] = ports_formset
            ctx['psu_formset'] = psu_formset
            return self.render_to_response(ctx)

        ports_formset.save()
        psu_formset.save()
        self.object.save()
        messages.success(self.request, 'Маршрутизатор обновлён.')
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse('app_units:equipment_detail', args=[self.object.pk])


class RouterDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    permission_required = PERM
    raise_exception = True
    model = Router
    template_name = 'switch_confirm_delete.html'

    def get_success_url(self):
        return reverse_lazy('app_units:router_list')


class PlaceOptionsView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """
    AJAX: возвращает список дочерних узлов для каскадного выбора места.
    Параметры:
      level = subject|region|territory|area|building|room|box
      parent = id родителя (или пусто — все)
    Ответ: [{id, name}, ...]
    """
    permission_required = PERM
    raise_exception = True

    # Модель + поле родителя для каждого уровня
    LEVEL_MODEL = {
        'region':    (TerritorialRegion,   'territorial_subject'),
        'territory': (Territory,           'territorial_region'),
        'area':      (Area,                'territory'),
        'building':  (Building,            'area'),
        'room':      (Room,                'building'),
        'box':       (TelecomBox,          'room'),
    }

    def get(self, request):
        level = request.GET.get('level', '')
        parent_id = request.GET.get('parent', '').strip()

        if level not in self.LEVEL_MODEL:
            return JsonResponse([], safe=False)

        model, parent_field = self.LEVEL_MODEL[level]
        qs = model.objects.filter(is_active=True).order_by('name')
        if parent_id.isdigit():
            qs = qs.filter(**{f'{parent_field}_id': int(parent_id)})

        return JsonResponse(
            list(qs.values('id', 'name')),
            safe=False,
        )
