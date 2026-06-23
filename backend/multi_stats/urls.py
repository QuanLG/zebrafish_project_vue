from django.urls import path
from . import views

app_name = 'multi_stats'

urlpatterns = [
    path('upload/', views.StatsUploadView.as_view(), name='upload'),
    path('sample-data/', views.StatsSampleDataView.as_view(), name='sample_data'),
    path('comparison-groups/', views.StatsComparisonGroupsView.as_view(), name='comparison_groups'),
    path('update-filter/', views.StatsUpdateFilterView.as_view(), name='update_filter'),
    path('generate-chart/', views.StatsGenerateChartView.as_view(), name='generate_chart'),
    path('download-charts/', views.StatsDownloadChartsView.as_view(), name='download_charts'),
]
