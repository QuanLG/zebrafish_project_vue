from django.urls import path
from . import views

app_name = 'antioxidant_report'

urlpatterns = [
    path('upload/', views.AntioxidantUploadView.as_view(), name='upload'),
    path('config/', views.AntioxidantConfigView.as_view(), name='config'),
    path('update-filter/', views.AntioxidantFilterView.as_view(), name='update_filter'),
    path('statistics/', views.AntioxidantStatsView.as_view(), name='statistics'),
    path('conclusion/', views.AntioxidantConclusionView.as_view(), name='conclusion'),
    path('generate/', views.AntioxidantGenerateView.as_view(), name='generate'),
    path('download/', views.AntioxidantDownloadView.as_view(), name='download'),
]
