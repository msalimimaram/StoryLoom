from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .auth_views import CurrentUserView
from .views import AssetViewSet, BookViewSet, ChapterViewSet, NoteViewSet, WorkflowStageViewSet, health

router = DefaultRouter()
router.register("books", BookViewSet, basename="book")
router.register("assets", AssetViewSet, basename="asset")
router.register("chapters", ChapterViewSet, basename="chapter")
router.register("notes", NoteViewSet, basename="note")
router.register("workflow-stages", WorkflowStageViewSet, basename="workflow-stage")

urlpatterns = [
    path("health/", health, name="health"),
    path("auth/", include("core.auth_urls")),
    path("", include(router.urls)),
]
