from django.urls import path
from . import views

urlpatterns = [

    # PAGES (HTML)
    path('', views.dashboard, name='dashboard'),
    path('descriptive/', views.descriptive_page, name='descriptive'),
    path('trend/', views.trend_page, name='trend'),
    path('forecast/', views.forecast_page, name='forecast'),
    path('add-data/', views.add_data, name='add_data'),
    path('report/', views.generate_report, name='report'),

    # APIs (JSON)
    path('api/descriptive/', views.descriptive_api),
    path('api/trend/', views.trend_api),
    path('api/forecast/', views.forecast_api),

]