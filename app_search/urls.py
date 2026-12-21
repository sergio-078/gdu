from django.urls import path
from . import views

app_name = 'app_search'

urlpatterns = [
    path('', views.SearchView.as_view(), name='search'),
    path('export/', views.SearchExportView.as_view(), name='export'),
    path('api/field-meta/', views.FieldMetaView.as_view(), name='api_field_meta'),
]
