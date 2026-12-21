from django import forms
from app_search.registry import (
    REGISTRY, get_entity, entities_by_group,
    OPERATORS_BY_TYPE, OPERATOR_LABELS, ISNULL_CHOICES,
)


class SearchEntityChoiceForm(forms.Form):
    """Форма выбора сущности (GET)."""
    entity = forms.ChoiceField(
        label='Раздел поиска', required=True,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [('', '— выберите раздел —')]
        for group, items in entities_by_group():
            choices.append((group, [(e.key, e.label) for e in items]))
        # Django ChoiceField поддерживает вложенные списки? Нет — только плоские.
        # Используем плоский список с группами через OPTGROUP (сгруппированные choices):
        grouped = []
        for group, items in entities_by_group():
            grouped.append((group, [(e.key, e.label) for e in items]))
        self.fields['entity'].choices = [('', '— выберите раздел —')] + grouped


class ConditionForm(forms.Form):
    """Одно условие поиска: поле + оператор + значение."""
    field = forms.ChoiceField(label='Поле', required=True)
    operator = forms.ChoiceField(label='Оператор', required=True)
    value = forms.CharField(label='Значение', required=False)

    def __init__(self, *args, entity=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.entity = entity
        if entity:
            field_choices = [('', '— поле —')] + [
                (f.name, f.label) for f in entity.fields if f.is_filter
            ]
        else:
            field_choices = [('', '— поле —')]
        self.fields['field'].choices = field_choices
        self.fields['field'].widget.attrs.update({'class': 'form-select form-select-sm'})
        # operator и value будут переопределены в __init__ после уточнения field
        self._setup_operator_and_value()

    def _setup_operator_and_value(self):
        entity = self.entity
        field_name = None
        if self.is_bound:
            field_name = self.data.get(self.add_prefix('field'), '')
        elif self.initial:
            field_name = self.initial.get('field', '')

        # допустимые операторы для поля
        if entity and field_name and field_name in entity.fields_by_name:
            ops = entity.get_operator_choices(field_name)
            field = entity.fields_by_name[field_name]
        else:
            # все операторы — на случай, если поле не выбрано
            ops = [(op, OPERATOR_LABELS.get(op, op))
                   for op in OPERATORS_BY_TYPE['str']]
            field = None

        self.fields['operator'].choices = [('', '— оператор —')] + ops
        self.fields['operator'].widget.attrs.update({'class': 'form-select form-select-sm'})

        # Для FK — select из choices/choices_queryset; для bool — select; для date — date input
        if field:
            if field.field_type == 'fk':
                choices = field.choices
                if choices is None and field.choices_queryset:
                    try:
                        choices = field.choices_queryset()
                    except Exception:
                        choices = []
                choices = choices or []
                self.fields['value'].widget = forms.Select(
                    choices=[('', '— значение —')] + list(choices),
                    attrs={'class': 'form-select form-select-sm'},
                )
            elif field.field_type == 'bool':
                self.fields['value'].widget = forms.Select(
                    choices=[('', '— значение —'), ('1', 'Да'), ('0', 'Нет')],
                    attrs={'class': 'form-select form-select-sm'},
                )
            elif field.field_type == 'date':
                self.fields['value'].widget = forms.DateInput(
                    attrs={'type': 'date', 'class': 'form-control form-control-sm'},
                )
            else:
                self.fields['value'].widget = forms.TextInput(
                    attrs={'class': 'form-control form-control-sm'},
                )

        # Для isnull значение — select «пусто / не пусто»
        if self.is_bound:
            op = self.data.get(self.add_prefix('operator'), '')
            if op == 'isnull':
                self.fields['value'].widget = forms.Select(
                    choices=[('', '— значение —')] + list(ISNULL_CHOICES),
                    attrs={'class': 'form-select form-select-sm'},
                )

    def clean(self):
        cleaned = super().clean()
        field_name = cleaned.get('field')
        operator = cleaned.get('operator')
        value = cleaned.get('value')
        entity = self.entity

        if not entity or not field_name:
            return cleaned

        field = entity.fields_by_name.get(field_name)
        if not field:
            raise forms.ValidationError('Поле не найдено.')
        if operator not in entity.get_operators(field_name):
            raise forms.ValidationError('Недопустимый оператор для этого поля.')

        # Нормализация значения
        if operator == 'isnull':
            if value not in ('0', '1'):
                raise forms.ValidationError('Выберите «пусто» или «не пусто».')
            cleaned['value'] = value
            return cleaned

        if value in (None, ''):
            raise forms.ValidationError('Укажите значение.')

        if field.field_type == 'bool':
            cleaned['value'] = value in ('1', 'True', 'true')
        elif field.field_type == 'int':
            try:
                cleaned['value'] = int(value)
            except (TypeError, ValueError):
                raise forms.ValidationError('Ожидается целое число.')
        elif field.field_type == 'date':
            from datetime import date
            try:
                cleaned['value'] = date.fromisoformat(value)
            except ValueError:
                raise forms.ValidationError('Ожидается дата в формате YYYY-MM-DD.')
        elif field.field_type == 'fk':
            if operator == 'in':
                try:
                    cleaned['value'] = [int(x.strip()) for x in value.split(',') if x.strip()]
                except ValueError:
                    raise forms.ValidationError('Ожидается список id через запятую.')
            else:
                try:
                    cleaned['value'] = int(value)
                except (TypeError, ValueError):
                    raise forms.ValidationError('Ожидается id.')
        # str — как есть

        return cleaned


class ConditionFormSet(forms.BaseFormSet):
    def __init__(self, *args, entity=None, **kwargs):
        self.entity = entity
        super().__init__(*args, **kwargs)

    def get_form_kwargs(self, index):
        kwargs = super().get_form_kwargs(index)
        kwargs['entity'] = self.entity
        return kwargs

    @property
    def empty_form(self):
        form = self.form(
            auto_id=self.auto_id,
            prefix=self.add_prefix('__prefix__'),
            empty_permitted=True,
            use_required_attribute=False,
            **self.get_form_kwargs(None),
        )
        self.add_fields(form, None)
        return form


ConditionFormSetFactory = forms.formset_factory(
    ConditionForm, formset=ConditionFormSet, extra=0, can_delete=True,
)


class SearchForm(forms.Form):
    """
    Основная форма поиска: колонки результата.
    Условия — отдельный формсет (ConditionFormSetFactory).
    """
    columns = forms.MultipleChoiceField(
        label='Колонки результата',
        required=False,
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
    )

    def __init__(self, *args, entity=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.entity = entity
        if entity:
            self.fields['columns'].choices = [
                (f.name, f.label) for f in entity.fields if f.is_column
            ]
            if not self.is_bound and entity.default_columns:
                self.fields['columns'].initial = list(entity.default_columns)
