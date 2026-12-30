from django.urls import path
from students import views

urlpatterns = [
    path("", views.home, name="home"),
    path("students/add/", views.student_form, name="add_student"),
    path("students/", views.records, name="records"),
    path("students/<str:key>/edit/", views.student_form, name="edit_student"),
    path("students/<str:key>/delete/", views.delete_student, name="delete_student"),
    path("students/export/", views.export_json, name="export_json"),
    path("students/import/", views.import_json, name="import_json"),
    path("courses/", views.courses, name="courses"),
    path("courses/<str:key>/edit/", views.courses, name="edit_course"),
    path("courses/<str:key>/delete/", views.delete_course, name="delete_course"),
    path("about/", views.page, {"name": "about"}, name="about"),
    path("contact/", views.page, {"name": "contact"}, name="contact"),
]
