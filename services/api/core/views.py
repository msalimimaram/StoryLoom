import hashlib
import json

from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from rest_framework import status, viewsets
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import AuditEvent, Book, BookMembership, BookRevision, Chapter, Note, WorkflowStage
from .permissions import BookAccessPermission, ChapterAccessPermission
from .serializers import BookSerializer, ChapterSerializer, NoteSerializer, WorkflowStageSerializer


DEFAULT_WORKFLOW = [
    ("ideation", "Ideation"),
    ("concept", "Book concept"),
    ("characters", "Character development"),
    ("worldbuilding", "World building"),
    ("plot", "Plot development"),
    ("planning", "Chapter planning"),
    ("drafting", "Drafting"),
    ("review", "Review"),
    ("editing", "Editing and final production"),
]


@require_GET
def health(request):
    return JsonResponse({"status": "ok", "service": "storyloom-api", "api_version": "v1"})


class RevisionConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This book has changed since you opened it. Reload and merge your edits before saving."
    default_code = "revision_conflict"


class BookViewSet(viewsets.ModelViewSet):
    serializer_class = BookSerializer
    permission_classes = [IsAuthenticated, BookAccessPermission]

    def get_queryset(self):
        return Book.objects.filter(
            Q(owner=self.request.user) | Q(memberships__user=self.request.user)
        ).distinct()

    @transaction.atomic
    def perform_create(self, serializer):
        book = serializer.save(owner=self.request.user)
        self._record_revision(book)
        WorkflowStage.objects.bulk_create([
            WorkflowStage(book=book, key=key, title=title, position=index)
            for index, (key, title) in enumerate(DEFAULT_WORKFLOW)
        ])
        AuditEvent.objects.create(actor=self.request.user, book=book, event_type="book.created")

    @transaction.atomic
    def perform_update(self, serializer):
        book = Book.objects.select_for_update().get(pk=serializer.instance.pk)
        expected = serializer.validated_data.pop("expected_revision")
        if expected != book.revision_number:
            raise RevisionConflict()
        serializer.instance = book
        updated = serializer.save(revision_number=book.revision_number + 1)
        self._record_revision(updated)
        AuditEvent.objects.create(
            actor=self.request.user,
            book=updated,
            event_type="book.updated",
            metadata={"revision": updated.revision_number},
        )

    def _record_revision(self, book):
        previous = book.revisions.order_by("-number").first()
        previous_hash = previous.content_hash if previous else ""
        canonical = json.dumps(book.document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = hashlib.sha256(f"{previous_hash}:{canonical}".encode("utf-8")).hexdigest()
        BookRevision.objects.create(
            book=book,
            number=book.revision_number,
            author=self.request.user,
            document=book.document,
            content_hash=digest,
            previous_hash=previous_hash,
        )


class ChapterViewSet(viewsets.ModelViewSet):
    serializer_class = ChapterSerializer
    permission_classes = [IsAuthenticated, ChapterAccessPermission]

    def get_queryset(self):
        return Chapter.objects.filter(
            Q(book__owner=self.request.user) | Q(book__memberships__user=self.request.user)
        ).distinct()

    def perform_create(self, serializer):
        book = Book.objects.filter(
            Q(owner=self.request.user) | Q(memberships__user=self.request.user, memberships__role=BookMembership.Role.EDITOR),
            pk=self.request.data.get("book"),
        ).first()
        if not book:
            raise PermissionDenied("You do not have permission to add chapters to this book.")
        serializer.save(book=book)


class NoteViewSet(viewsets.ModelViewSet):
    serializer_class = NoteSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Note.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        book = serializer.validated_data.get("book")
        if book and not Book.objects.filter(
            Q(owner=self.request.user) | Q(memberships__user=self.request.user),
            pk=book.pk,
        ).exists():
            raise PermissionDenied("You do not have access to this book.")
        serializer.save(owner=self.request.user)


class WorkflowStageViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = WorkflowStageSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return WorkflowStage.objects.filter(
            Q(book__owner=self.request.user) | Q(book__memberships__user=self.request.user)
        ).distinct()

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        can_edit = instance.book.owner_id == request.user.id or BookMembership.objects.filter(
            book=instance.book, user=request.user, role=BookMembership.Role.EDITOR
        ).exists()
        if not can_edit:
            raise PermissionDenied("You cannot update this workflow.")
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        can_edit = instance.book.owner_id == request.user.id or BookMembership.objects.filter(
            book=instance.book, user=request.user, role=BookMembership.Role.EDITOR
        ).exists()
        if not can_edit:
            raise PermissionDenied("You cannot update this workflow.")
        serializer = self.get_serializer(instance, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
