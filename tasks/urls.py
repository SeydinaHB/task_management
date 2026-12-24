from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("inscription/", views.signup, name="signup"),
    path("connexion/", auth_views.LoginView.as_view(), name="login"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="logout"),
    path("listes/nouvelle/", views.list_create, name="list_create"),
    path("listes/<int:pk>/", views.list_detail, name="list_detail"),
    path("listes/<int:pk>/taches/nouvelle/", views.task_create, name="task_create"),
    path("taches/<int:pk>/", views.task_detail, name="task_detail"),
    path("listes/<int:pk>/membres/<int:user_id>/retirer/", views.member_remove,name="member_remove" ),
    path("listes/<int:pk>/modifier/", views.list_edit, name="list_edit"),
    path("taches/<int:pk>/modifier/", views.task_edit, name="task_edit"),
    path("listes/<int:pk>/supprimer/", views.list_delete, name="list_delete"),
    path("listes/", views.list_index, name="list_index"),
    path("mes-taches/", views.my_tasks, name="my_tasks"),
]