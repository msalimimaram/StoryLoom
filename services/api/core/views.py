import hashlib
import json

from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import AuditEvent, Book, BookRevision
from .serializers import BookSerializer


@require_GET
def health(request):
    return JsonResponse({
        "status": "ok",
        "service": "storyloom-api",
        "api_version": "v1",
    })


class BookViewSet(viewsets.ModelViewSet):
    serializer_class = BookSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Private by default: a user can only discover books they own.
        return Book.objects.filter(owner=self.request.user)

    @transaction.atomic
    def perform_create(self, serializer):
        book = serializer.save(owner=self.request.user)
        self._record_revision(book)
        AuditEvent.objects.create(
            actor=self.request.user,
            book=book,
            event_type="book.created",
        )

    @transaction.atomic
    def perform_update(self, serializer):
        next_revision = serializer.instance.revision_number + 1
        book = serializer.save(revision_number=next_revision)
        self._record_revision(book)
        AuditEvent.objects.create(
            actor=self.request.user,
            book=book,
            event_type="book.updated",
            metadata={"revision": book.revision_number},
        )

    def _record_revision(self, book):
        canonical = json.dumps(
            book.document,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        BookRevision.objects.create(
            book=book,
            number=book.revision_number,
            author=self.request.user,
            document=book.document,
            content_hash=digest,
        )
