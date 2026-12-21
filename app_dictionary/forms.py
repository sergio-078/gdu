import re
from django import forms
from .models import (
    TerritorialSubject, TerritorialRegion, Territory, Area, Building,
    Room, TelecomBox, Country, Manufacturer, Type, Equipment, Status,
    Service, ServiceViolation, WorkType, DivisionCompany, DivisionUS,
    Partner, Role, PostUser, UserDictionary, PortType, PowerVoltage,
    EquipmentModification, LocationType
    )

class BootstrapFormMixin:
    """
    Автоматически проставляет классы Bootstrap:
      - для Select / SelectMultiple — form-select
      - для остальных полей — form-control

    Позволяет не перечислять widgets вручную в каждой форме.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs.setdefault('class', 'form-select')
            else:
                widget.attrs.setdefault('class', 'form-control')


class TerritorialSubjectForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = TerritorialSubject
        fields = ['name', 'is_active']


class TerritorialRegionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = TerritorialRegion
        fields = ['name', 'territorial_subject', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Показываем только активные субъекты в выпадающем списке
        self.fields['territorial_subject'].queryset = (
            TerritorialSubject.objects.filter(is_active=True)
        )


class TerritoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Territory
        fields = ['name', 'territorial_region', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Показываем только активные регионы
        self.fields['territorial_region'].queryset = (
            TerritorialRegion.objects.filter(is_active=True)
        )


class AreaForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Area
        fields = ['name', 'territory', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Показываем только активные территории
        self.fields['territory'].queryset = (
            Territory.objects.filter(is_active=True)
        )

class BuildingForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Building
        fields = ['name', 'area', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Показываем только активные территории
        self.fields['area'].queryset = (
            Area.objects.filter(is_active=True)
        )


class RoomForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Room
        fields = ['name', 'building', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Показываем только активные территории
        self.fields['building'].queryset = (
            Building.objects.filter(is_active=True)
        )


class TelecomBoxForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = TelecomBox
        fields = ['name', 'room', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Показываем только активные территории
        self.fields['room'].queryset = (
            Room.objects.filter(is_active=True)
        )


class CountryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Country
        fields = ['name', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }


class ManufacturerForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Manufacturer
        fields = ['name', 'name_short', 'country', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }

    def clean(self):
        cleaned = super().clean()
        name = (cleaned.get('name') or '').strip()
        if name:
            qs = Manufacturer.objects.filter(name__iexact=name)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    'Такой производитель оборудования уже есть в справочнике.'
                )
        return cleaned


class TypeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Type
        fields = ['name', 'code', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }

    def clean_code(self):
        code = (self.cleaned_data.get('code') or '').strip().lower()
        if not re.match(r'^[a-z][a-z0-9_]*$', code):
            raise forms.ValidationError(
                'Код должен начинаться с латинской буквы и содержать только '
                'латинские буквы, цифры и подчёркивания (например: switch, router, ats, rrs).'
            )
        return code


class EquipmentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Equipment
        fields = ['type', 'vendor', 'name', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Только активные типы
        self.fields['type'].queryset = Type.objects.filter(is_active=True)

        # Производитель: только активные, в подписи — краткое имя, если задано
        self.fields['vendor'].queryset = Manufacturer.objects.filter(is_active=True)
        self.fields['vendor'].label_from_instance = (
            lambda m: f'{m.name_short} — {m.name}' if m.name_short else m.name
        )

        # Страна не выбирается — она привязана к производителю
        # (никакого поля country в форме нет)

    def clean(self):
        cleaned = super().clean()
        type_  = cleaned.get('type')
        vendor = cleaned.get('vendor')
        name   = (cleaned.get('name') or '').strip()
        if type_ and vendor and name:
            qs = Equipment.objects.filter(
                type=type_, vendor=vendor, name__iexact=name,
            )
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    'Такое оборудование (тип + производитель + модель) уже есть в справочнике.'
                )
        return cleaned


class StatusForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Status
        fields = ['name', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }


class ServiceForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Service
        fields = ['name', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }


class ServiceViolationForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = ServiceViolation
        fields = ['name', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }


class WorkTypeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = WorkType
        fields = ['name', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }


class DivisionCompanyForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = DivisionCompany
        fields = ['name', 'is_active', 'contact', 'comment']
        widgets = {
            'contact': forms.Textarea(attrs={'rows': 6, 'cols': 80}),
            'comment': forms.Textarea(attrs={'rows': 3, 'cols': 80}),
        }


class DivisionUSForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = DivisionUS
        fields = ['name', 'is_active', 'contact', 'comment']
        widgets = {
            'contact': forms.Textarea(attrs={'rows': 6, 'cols': 80}),
            'comment': forms.Textarea(attrs={'rows': 3, 'cols': 80}),
        }


class PartnerForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Partner
        fields = ['name', 'is_active', 'contact', 'comment']
        widgets = {
            'contact': forms.Textarea(attrs={'rows': 6, 'cols': 80}),
            'comment': forms.Textarea(attrs={'rows': 3, 'cols': 80}),
        }


class RoleForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Role
        fields = ['name', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }


class PostUserForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = PostUser
        fields = ['name', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }


class UserDictionaryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = UserDictionary
        fields = ['role', 'name', 'post', 'division', 'account', 'is_active', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Только активные должности
        self.fields['post'].queryset = PostUser.objects.filter(is_active=True)

        # Только активные Роли
        self.fields['role'].queryset = Role.objects.filter(is_active=True)
        
      # Только активные Должности
        self.fields['division'].queryset = DivisionUS.objects.filter(is_active=True)


    def clean(self):
        cleaned = super().clean()
        post_  = cleaned.get('post')
        role = cleaned.get('role')
        division = cleaned.get('division')
        name   = (cleaned.get('name') or '').strip()
        account   = (cleaned.get('account') or '').strip()
        if post_ and role and division and name and account:
            qs = UserDictionary.objects.filter(
                post=post_, role=role, division=division, name__iexact=name, account__iexact=account,
            )
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    'Такой Пользователь уже есть в справочнике.'
                )
        return cleaned


class PortTypeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = PortType
        fields = ['name', 'is_active', 'comment']
        widgets = {'comment': forms.Textarea(attrs={'rows': 3})}


class PowerVoltageForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = PowerVoltage
        fields = ['name', 'is_active', 'comment']
        widgets = {'comment': forms.Textarea(attrs={'rows': 3})}


class EquipmentModificationForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = EquipmentModification
        fields = ['equipment', 'name', 'is_active', 'comment']
        widgets = {'comment': forms.Textarea(attrs={'rows': 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['equipment'].queryset = Equipment.objects.filter(is_active=True)

    def clean(self):
        cleaned = super().clean()
        equipment = cleaned.get('equipment')
        name = (cleaned.get('name') or '').strip()
        if equipment and name:
            qs = EquipmentModification.objects.filter(
                equipment=equipment, name__iexact=name,
            )
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    'Такая модификация для выбранной модели уже есть.'
                )
        return cleaned


class LocationTypeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = LocationType
        fields = ['name', 'is_active', 'comment']
        widgets = {'comment': forms.Textarea(attrs={'rows': 3})}

