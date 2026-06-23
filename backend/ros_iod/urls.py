from django.urls import path
from . import views

app_name = 'ros_iod'

urlpatterns = [
    path('upload/', views.RosUploadView.as_view(), name='upload'),
    path('folders/', views.RosFoldersView.as_view(), name='folders'),
    path('analyze-single/', views.RosAnalyzeSingleView.as_view(), name='analyze_single'),
    path('analyze-batch/', views.RosAnalyzeBatchView.as_view(), name='analyze_batch'),
    path('download/', views.RosDownloadView.as_view(), name='download'),
]
