from django.urls import path
from . import views

app_name = 'usage_tracker'

urlpatterns = [
    path('check/', views.UsageCheckView.as_view(), name='usage_check'),
    path('record/', views.UsageRecordView.as_view(), name='usage_record'),
]
