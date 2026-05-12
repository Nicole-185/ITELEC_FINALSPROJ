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

    path('login/',    views.login_view,    name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/',   views.logout_view,   name='logout'),

    path('barangay/delete/<int:pk>/', views.delete_barangay, name='delete_barangay'),
    path('waste-type/delete/<int:pk>/', views.delete_waste_type, name='delete_waste_type'),
    path('collection/delete/<int:pk>/', views.delete_collection, name='delete_collection'),
    path('landfill/delete/<int:pk>/', views.delete_landfill, name='delete_landfill'),

    path('barangay/edit/<int:pk>/', views.edit_barangay, name='edit_barangay'),
    path('waste-type/edit/<int:pk>/', views.edit_waste_type, name='edit_waste_type'),
    path('collection/edit/<int:pk>/', views.edit_collection, name='edit_collection'),
    path('landfill/edit/<int:pk>/', views.edit_landfill, name='edit_landfill'),
]