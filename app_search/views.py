import io
from datetime import datetime

from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect
from django.urls import reverse
from django.views import View

from app_search.registry import get_entity, entities_by_group, REGISTRY
from app_search.forms import (
    SearchEntityChoiceForm, SearchForm, ConditionFormSetFactory,
)


PERM = 'app_search.can_search'
PAGE_SIZE = 50


# ===================================================================
# Вспомогательное: построение queryset по условиям
# ===================================================================

def _apply_conditions(qs, entity, conditions):
    """Применяет условия формсета к queryset. Условия объединяются по AND."""
    for cond in conditions:
        if not cond or cond.get('DELETE'):
            continue
        field_name = cond.get('field')
        operator = cond.get('operator')
        value = cond.get('value')
        if not field_name or not operator:
            continue
        field = entity.fields_by_name.get(field_name)
        if not field:
            continue

        if operator == 'isnull':
            is_empty = value in ('1', True)
            if field.field_type == 'str':
                # Для строк «пусто» = NULL ИЛИ ''
                q_empty = (
                    Q(**{f'{field.lookup}__isnull': True})
                    | Q(**{field.lookup: ''})
                )
                q = q_empty if is_empty else ~q_empty
            else:
                q = Q(**{f'{field.lookup}__isnull': is_empty})
        elif operator == 'in' and field.field_type == 'fk':
            ids = value if isinstance(value, list) else []
            q = Q(**{f'{field.lookup}__in': ids})
        else:
            q = Q(**{f'{field.lookup}__{operator}': value})

        qs = qs.filter(q)
    return qs


def _build_queryset(entity, form, formset):
    """Строит queryset по выбранной сущности и условиям формы/формсета."""
    qs = entity.model.objects.all()
    if entity.base_queryset:
        qs = entity.base_queryset(qs)
    if entity.select_related:
        qs = qs.select_related(*entity.select_related)
    if entity.prefetch_related:
        qs = qs.prefetch_related(*entity.prefetch_related)
    conditions = formset.cleaned_data if formset.is_valid() else []
    qs = _apply_conditions(qs, entity, conditions)
    columns = form.cleaned_data.get('columns') or []
    if columns:
        first_field = entity.fields_by_name.get(columns[0])
        if first_field:
            qs = qs.order_by(first_field.lookup)
    else:
        qs = qs.order_by('pk')
    return qs


def _resolve_cell(obj, field):
    """Достаёт значение поля для отображения (FK → str, date → formatted, bool → Да/Нет)."""
    value = obj
    for part in field.lookup.split('__'):
        value = getattr(value, part, None)
        if value is None:
            break

    if value is None:
        return '—'
    if field.field_type == 'bool':
        return 'Да' if value else 'Нет'
    if field.field_type == 'date':
        try:
            return value.strftime('%d.%m.%Y')
        except AttributeError:
            return str(value)
    return str(value)


# ===================================================================
# Основная вьюха поиска
# ===================================================================

class SearchView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = PERM
    raise_exception = True
    template_name = 'search.html'

    def get(self, request):
        entity_key = request.GET.get('entity', '')
        entity = get_entity(entity_key) if entity_key else None
        if entity is None:
            return render(request, self.template_name, {
                'entity_choice_form': SearchEntityChoiceForm(initial={'entity': entity_key}),
                'entity': None,
            })

        form = SearchForm(entity=entity)
        formset = ConditionFormSetFactory(prefix='conditions', entity=entity)

        return render(request, self.template_name, {
            'entity_choice_form': SearchEntityChoiceForm(initial={'entity': entity_key}),
            'entity': entity,
            'form': form,
            'formset': formset,
            'results': None,
        })

    def post(self, request):
        entity_key = request.POST.get('entity', '')
        entity = get_entity(entity_key)
        if entity is None:
            return redirect('app_search:search')

        form = SearchForm(request.POST, entity=entity)
        formset = ConditionFormSetFactory(
            request.POST, prefix='conditions', entity=entity,
        )

        ctx = {
            'entity_choice_form': SearchEntityChoiceForm(initial={'entity': entity_key}),
            'entity': entity,
            'form': form,
            'formset': formset,
            'results': None,
            'selected_columns': request.POST.getlist('columns'),
        }

        if not (form.is_valid() and formset.is_valid()):
            return render(request, self.template_name, ctx)

        qs = _build_queryset(entity, form, formset)
        columns = form.cleaned_data.get('columns') or []
        selected_fields = [
            entity.fields_by_name[c] for c in columns
            if c in entity.fields_by_name
        ]

        if request.POST.get('export'):
            return self._export_xlsx(entity, qs, selected_fields)

        paginator = Paginator(qs, PAGE_SIZE)
        page_obj = paginator.get_page(request.GET.get('page') or 1)

        rows = []
        for obj in page_obj.object_list:
            rows.append({
                'obj': obj,
                'cells': [_resolve_cell(obj, f) for f in selected_fields],
            })

        ctx.update({
            'results': {
                'total': paginator.count,
                'columns': selected_fields,
                'rows': rows,
                'page_obj': page_obj,
                'paginator': paginator,
            },
            'selected_columns': columns,
        })
        return render(request, self.template_name, ctx)

    # ------------------------------------------------------------------
    def _export_xlsx(self, entity, qs, selected_fields):
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.title = entity.label[:31] or 'Результат'

        ws.append([f.label for f in selected_fields])
        for obj in qs:
            ws.append([_resolve_cell(obj, f) for f in selected_fields])

        for col_idx, field in enumerate(selected_fields, start=1):
            max_len = len(field.label)
            for row_idx in range(2, min(ws.max_row, 102) + 1):
                v = ws.cell(row=row_idx, column=col_idx).value
                if v is not None:
                    max_len = max(max_len, len(str(v)))
            ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = \
                min(max_len + 2, 60)

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)

        filename = f'search_{entity.key}_{datetime.now():%Y%m%d_%H%M%S}.xlsx'
        response = HttpResponse(
            buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response


# ===================================================================
# Отдельная вьюха экспорта
# ===================================================================

class SearchExportView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = PERM
    raise_exception = True

    def post(self, request):
        entity_key = request.POST.get('entity', '')
        entity = get_entity(entity_key)
        if entity is None:
            return redirect('app_search:search')

        form = SearchForm(request.POST, entity=entity)
        formset = ConditionFormSetFactory(
            request.POST, prefix='conditions', entity=entity,
        )
        if not (form.is_valid() and formset.is_valid()):
            return redirect(f"{reverse('app_search:search')}?entity={entity_key}")

        qs = _build_queryset(entity, form, formset)
        columns = form.cleaned_data.get('columns') or []
        selected_fields = [
            entity.fields_by_name[c] for c in columns
            if c in entity.fields_by_name
        ]
        return self._export_xlsx(entity, qs, selected_fields)

    def _export_xlsx(self, entity, qs, selected_fields):
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.title = entity.label[:31] or 'Результат'
        ws.append([f.label for f in selected_fields])
        for obj in qs:
            ws.append([_resolve_cell(obj, f) for f in selected_fields])

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        filename = f'search_{entity.key}_{datetime.now():%Y%m%d_%H%M%S}.xlsx'
        response = HttpResponse(
            buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response


# ===================================================================
# AJAX: метаданные поля
# ===================================================================

class FieldMetaView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """AJAX: метаданные поля (операторы, widget, choices)."""
    permission_required = PERM
    raise_exception = True

    def get(self, request):
        entity_key = request.GET.get('entity', '')
        field_name = request.GET.get('field', '')
        operator = request.GET.get('operator', '')
        entity = get_entity(entity_key)
        if not entity:
            return JsonResponse({'error': 'entity not found'}, status=404)
        field = entity.fields_by_name.get(field_name)
        if not field:
            return JsonResponse({'error': 'field not found'}, status=404)

        ops = entity.get_operator_choices(field_name)

        if operator == 'isnull':
            widget = 'select'
            choices = [('', '— значение —'), ('1', 'пусто'), ('0', 'не пусто')]
        elif field.field_type == 'fk':
            widget = 'select'
            choices = field.choices
            if choices is None and field.choices_queryset:
                try:
                    choices = field.choices_queryset()
                except Exception:
                    choices = []
            choices = [('', '— значение —')] + list(choices or [])
        elif field.field_type == 'bool':
            widget = 'select'
            choices = [('', '— значение —'), ('1', 'Да'), ('0', 'Нет')]
        elif field.field_type == 'date':
            widget = 'date'
            choices = []
        elif field.field_type == 'int':
            widget = 'number'
            choices = []
        else:
            widget = 'text'
            choices = []

        return JsonResponse({
            'operators': [{'value': op, 'label': label} for op, label in ops],
            'widget': widget,
            'choices': [{'value': v, 'label': l} for v, l in choices],
        })
