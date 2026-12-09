from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path
from journal import views
admin.site.site_header='NEX Attendance / Администрирование'
admin.site.site_title='NEX Attendance'
urlpatterns=[
    path('',views.dashboard,name='dashboard'),
    path('login/',auth_views.LoginView.as_view(template_name='registration/login.html'),name='login'),
    path('logout/',auth_views.LogoutView.as_view(),name='logout'),
    path('groups/<int:pk>/',views.group_detail,name='group'),
    path('groups/<int:pk>/attendance/',views.attendance,name='attendance'),
    path('groups/<int:pk>/export/',views.export_csv,name='export'),
    path('admin/',admin.site.urls),
    path('health/',views.health),
]
