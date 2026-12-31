from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path
from myapp import views

urlpatterns=[
    path("admin/",admin.site.urls),
    path("api/catalog/",views.catalog),
    path("api/manage/add/",views.manage_game,{"action":"add"}),
    path("api/manage/game/<int:pk>/<str:action>/",views.manage_game),
    path("api/manage/records/",views.library_records),
    path("api/manage/records/<int:pk>/remove/",views.remove_record),
    path("api/account/<str:action>/",views.account),
    path("api/game/<int:pk>/reviews/",views.reviews),
    path("api/game/<int:pk>/<str:action>/",views.update),
]+static(settings.MEDIA_URL,document_root=settings.MEDIA_ROOT)


from django.views.static import serve
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from myapp.social import community, contact, member
urlpatterns += [
    path("api/token/",TokenObtainPairView.as_view()),
    path("api/token/refresh/",TokenRefreshView.as_view()),
    path("api/community/",community),
    path("api/member/<int:pk>/",member),
    path("api/contact/<int:pk>/",contact),
    path("",serve,{"path":"index.html","document_root":settings.UI}),
    path("assets/<path:path>",serve,{"document_root":settings.UI / "assets"}),
]


urlpatterns += [path("media/<path:path>",serve,{"document_root":settings.MEDIA_ROOT})]
