from django.urls import path
from . import real_research_views as views

urlpatterns = [
    path("overview/", views.overview, name="real_research_overview"),
    path("records/", views.records, name="real_research_records"),
    path("records/<int:record_id>/", views.record_detail, name="real_research_record_detail"),
    path("teachers/", views.teachers, name="real_research_teachers"),
    path("teachers/<str:employee_no>/", views.teacher_detail, name="real_research_teacher"),
    path("cooperation/", views.cooperation, name="real_research_cooperation"),
    path("education-map/", views.education_map, name="real_research_education_map"),
]
