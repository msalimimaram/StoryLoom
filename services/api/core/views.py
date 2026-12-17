import hashlib
import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, JsonResponse, StreamingHttpResponse
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_GET
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Asset, AuditEvent, Book, BookMembership, BookRevision, Chapter, ChapterRevision, Note, WorkflowStage
from .permissions import BookAccessPermission, ChapterAccessPermission
from .serializers import (
    AssetSerializer,
    BookMembershipSerializer,
    BookRevisionSerializer,
    BookSerializer,
    ChapterRevisionSerializer,
    ChapterSerializer,
    NoteSerializer,
    WorkflowStageSerializer,
)

User = get_user_model()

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
    default_detail = "This document has changed since you opened it. Reload and merge your edits before saving."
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

    def perform_destroy(self, instance):
        if instance.owner_id != self.request.user.id:
            raise PermissionDenied("Only the book owner can delete this book.")
        instance.delete()

    @action(detail=True, methods=["get"], url_path="integrity")
    def integrity(self, request, pk=None):
        book = self.get_object()
        previous_hash = ""
        broken = []
        revisions = book.revisions.order_by("number")
        for revision in revisions:
            canonical = json.dumps(revision.document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            expected_hash = hashlib.sha256(f"{previous_hash}:{canonical}".encode("utf-8")).hexdigest()
            if revision.previous_hash != previous_hash or revision.content_hash != expected_hash:
                broken.append(revision.number)
            previous_hash = revision.content_hash
        return Response({
            "valid": not broken,
            "revisions_checked": revisions.count(),
            "broken_revisions": broken,
            "latest_revision": book.revision_number,
        })

    @action(detail=True, methods=["get", "post"], url_path="revisions")
    def revisions(self, request, pk=None):
        book = self.get_object()
        if request.method == "GET":
            queryset = book.revisions.select_related("author").all()
            return Response(BookRevisionSerializer(queryset, many=True).data)

        expected = request.data.get("expected_revision")
        revision_id = request.data.get("revision_id")
        if expected is None or revision_id is None:
            raise ValidationError({"detail": "revision_id and expected_revision are required."})
        try:
            expected = int(expected)
        except (TypeError, ValueError):
            raise ValidationError({"expected_revision": "Must be an integer."})
        with transaction.atomic():
            locked_book = Book.objects.select_for_update().get(pk=book.pk)
            if expected != locked_book.revision_number:
                raise RevisionConflict()
            source = BookRevision.objects.filter(book=locked_book, pk=revision_id).first()
            if source is None:
                raise ValidationError({"revision_id": "Revision does not belong to this book."})
            locked_book.document = source.document
            locked_book.revision_number += 1
            locked_book.save(update_fields=["document", "revision_number", "updated_at"])
            self._record_revision(locked_book)
            AuditEvent.objects.create(
                actor=request.user,
                book=locked_book,
                event_type="book.revision_restored",
                metadata={"source_revision": source.number, "new_revision": locked_book.revision_number},
            )
        return Response(BookSerializer(locked_book).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get", "post"], url_path="members")
    def members(self, request, pk=None):
        book = self.get_object()
        if request.method == "GET":
            members = book.memberships.select_related("user").all()
            return Response(BookMembershipSerializer(members, many=True).data)
        if book.owner_id != request.user.id:
            raise PermissionDenied("Only the book owner can manage collaborators.")
        identity = request.data.get("username") or request.data.get("email")
        role = request.data.get("role", BookMembership.Role.READER)
        if not identity:
            raise ValidationError({"username": "Provide the username or email of an existing account."})
        if role not in BookMembership.Role.values:
            raise ValidationError({"role": "Unsupported collaborator role."})
        invited_user = User.objects.filter(
            Q(username__iexact=identity) | Q(email__iexact=identity)
        ).first()
        if invited_user is None:
            raise ValidationError({"username": "No existing StoryLoom account matches this identity."})
        if invited_user.pk == book.owner_id:
            raise ValidationError({"username": "The book owner already has full access."})
        membership, created = BookMembership.objects.update_or_create(
            book=book,
            user=invited_user,
            defaults={"role": role, "invited_by": request.user},
        )
        AuditEvent.objects.create(
            actor=request.user,
            book=book,
            event_type="book.member_added" if created else "book.member_role_updated",
            metadata={"member_id": invited_user.pk, "role": role},
        )
        return Response(
            BookMembershipSerializer(membership).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=["delete"], url_path=r"members/(?P<membership_id>[^/.]+)")
    def remove_member(self, request, pk=None, membership_id=None):
        book = self.get_object()
        if book.owner_id != request.user.id:
            raise PermissionDenied("Only the book owner can remove collaborators.")
        membership = BookMembership.objects.filter(book=book, pk=membership_id).first()
        if membership is None:
            raise ValidationError({"membership_id": "Collaborator was not found for this book."})
        member_id = membership.user_id
        membership.delete()
        AuditEvent.objects.create(
            actor=request.user,
            book=book,
            event_type="book.member_removed",
            metadata={"member_id": member_id},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _record_revision(self, book):
        previous = book.revisions.order_by("-number").first()
        previous_hash = previous.content_hash if previous else ""
        document_changed = previous is None or previous.document != book.document
        last_snapshot = book.revisions.filter(is_snapshot=True).order_by("-number").first()
        is_snapshot = document_changed and (
            last_snapshot is None or timezone.now() - last_snapshot.created_at >= timedelta(minutes=5)
        )
        canonical = json.dumps(book.document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = hashlib.sha256(f"{previous_hash}:{canonical}".encode("utf-8")).hexdigest()
        BookRevision.objects.create(
            book=book,
            number=book.revision_number,
            author=self.request.user,
            document=book.document,
            content_hash=digest,
            previous_hash=previous_hash,
            is_snapshot=is_snapshot,
        )


class ChapterViewSet(viewsets.ModelViewSet):
    serializer_class = ChapterSerializer
    permission_classes = [IsAuthenticated, ChapterAccessPermission]

    def get_queryset(self):
        return Chapter.objects.filter(
            Q(book__owner=self.request.user) | Q(book__memberships__user=self.request.user)
        ).distinct()

    @transaction.atomic
    def perform_create(self, serializer):
        book = Book.objects.filter(
            Q(owner=self.request.user) | Q(memberships__user=self.request.user, memberships__role=BookMembership.Role.EDITOR),
            pk=self.request.data.get("book"),
        ).first()
        if not book:
            raise PermissionDenied("You do not have permission to add chapters to this book.")
        chapter = serializer.save(book=book)
        self._record_revision(chapter)
        Book.objects.filter(pk=book.pk).update(updated_at=chapter.updated_at)
        AuditEvent.objects.create(actor=self.request.user, book=book, event_type="chapter.created", metadata={"chapter_id": str(chapter.id)})

    @transaction.atomic
    def perform_update(self, serializer):
        chapter = Chapter.objects.select_for_update().get(pk=serializer.instance.pk)
        expected = serializer.validated_data.pop("expected_revision")
        if expected != chapter.revision_number:
            raise RevisionConflict()
        serializer.instance = chapter
        updated = serializer.save(revision_number=chapter.revision_number + 1)
        self._record_revision(updated)
        Book.objects.filter(pk=updated.book_id).update(updated_at=updated.updated_at)
        AuditEvent.objects.create(
            actor=self.request.user,
            book=updated.book,
            event_type="chapter.updated",
            metadata={"chapter_id": str(updated.id), "revision": updated.revision_number},
        )

    @action(detail=True, methods=["get", "post"], url_path="revisions")
    def revisions(self, request, pk=None):
        chapter = self.get_object()
        if request.method == "GET":
            revisions = chapter.revisions.select_related("author").all()
            return Response(ChapterRevisionSerializer(revisions, many=True).data)
        expected = request.data.get("expected_revision")
        revision_id = request.data.get("revision_id")
        if expected is None or revision_id is None:
            raise ValidationError({"detail": "revision_id and expected_revision are required."})
        try:
            expected = int(expected)
        except (TypeError, ValueError):
            raise ValidationError({"expected_revision": "Must be an integer."})
        with transaction.atomic():
            locked = Chapter.objects.select_for_update().get(pk=chapter.pk)
            if expected != locked.revision_number:
                raise RevisionConflict()
            source = ChapterRevision.objects.filter(chapter=locked, pk=revision_id).first()
            if source is None:
                raise ValidationError({"revision_id": "Revision does not belong to this chapter."})
            locked.document = source.document
            locked.revision_number += 1
            locked.save(update_fields=["document", "revision_number", "updated_at"])
            self._record_revision(locked)
            Book.objects.filter(pk=locked.book_id).update(updated_at=locked.updated_at)
            AuditEvent.objects.create(
                actor=request.user,
                book=locked.book,
                event_type="chapter.revision_restored",
                metadata={"chapter_id": str(locked.id), "source_revision": source.number, "new_revision": locked.revision_number},
            )
        return Response(ChapterSerializer(locked).data)

    def _record_revision(self, chapter):
        previous = chapter.revisions.order_by("-number").first()
        previous_hash = previous.content_hash if previous else ""
        document_changed = previous is None or previous.document != chapter.document
        last_snapshot = chapter.revisions.filter(is_snapshot=True).order_by("-number").first()
        is_snapshot = document_changed and (
            last_snapshot is None or timezone.now() - last_snapshot.created_at >= timedelta(minutes=5)
        )
        canonical = json.dumps(chapter.document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = hashlib.sha256(f"{previous_hash}:{canonical}".encode("utf-8")).hexdigest()
        ChapterRevision.objects.create(
            chapter=chapter,
            number=chapter.revision_number,
            author=self.request.user,
            document=chapter.document,
            content_hash=digest,
            previous_hash=previous_hash,
            is_snapshot=is_snapshot,
        )


class NoteViewSet(viewsets.ModelViewSet):
    serializer_class = NoteSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Note.objects.filter(owner=self.request.user)

    def _ensure_book_access(self, serializer):
        book = serializer.validated_data.get("book", getattr(serializer.instance, "book", None))
        if book and not Book.objects.filter(
            Q(owner=self.request.user) | Q(memberships__user=self.request.user),
            pk=book.pk,
        ).exists():
            raise PermissionDenied("You do not have access to this book.")

    def perform_create(self, serializer):
        self._ensure_book_access(serializer)
        serializer.save(owner=self.request.user)

    def perform_update(self, serializer):
        self._ensure_book_access(serializer)
        serializer.save()


class AssetViewSet(viewsets.ModelViewSet):
    serializer_class = AssetSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_queryset(self):
        return Asset.objects.filter(
            Q(owner=self.request.user)
            | Q(book__owner=self.request.user)
            | Q(book__memberships__user=self.request.user)
        ).distinct()

    def perform_create(self, serializer):
        book = serializer.validated_data.get("book")
        if book and not Book.objects.filter(
            Q(owner=self.request.user)
            | Q(memberships__user=self.request.user, memberships__role=BookMembership.Role.EDITOR),
            pk=book.pk,
        ).exists():
            raise PermissionDenied("You do not have edit access to this book.")
        serializer.save(owner=self.request.user)

    def perform_destroy(self, instance):
        can_delete = instance.owner_id == self.request.user.id
        if instance.book_id and instance.book.owner_id == self.request.user.id:
            can_delete = True
        if not can_delete:
            raise PermissionDenied("Only the asset owner or book owner can delete this asset.")
        instance.file.delete(save=False)
        instance.delete()

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, pk=None):
        asset = self.get_object()
        is_safe_inline = asset.kind in {Asset.Kind.IMAGE, Asset.Kind.AUDIO, Asset.Kind.VIDEO}
        disposition = content_disposition_header(not is_safe_inline, asset.original_filename)
        range_header = request.headers.get("Range")
        if range_header:
            file_obj = asset.file.open("rb")
            size = asset.file_size
            try:
                unit, value = range_header.split("=", 1)
                if unit != "bytes" or "," in value:
                    raise ValueError
                start_text, end_text = value.split("-", 1)
                if not start_text:
                    suffix_length = int(end_text)
                    if suffix_length <= 0:
                        raise ValueError
                    start = max(size - suffix_length, 0)
                    end = size - 1
                else:
                    start = int(start_text)
                    end = int(end_text) if end_text else size - 1
                if start < 0 or end < start or start >= size:
                    raise ValueError
                end = min(end, size - 1)
            except (ValueError, TypeError):
                file_obj.close()
                response = Response(status=416)
                response["Content-Range"] = f"bytes */{size}"
                response["Accept-Ranges"] = "bytes"
                return response

            length = end - start + 1
            file_obj.seek(start)

            def stream_range():
                remaining = length
                try:
                    while remaining:
                        chunk = file_obj.read(min(64 * 1024, remaining))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                        yield chunk
                finally:
                    file_obj.close()

            response = StreamingHttpResponse(stream_range(), status=206, content_type=asset.content_type)
            response["Content-Range"] = f"bytes {start}-{end}/{size}"
            response["Content-Length"] = str(length)
        else:
            response = FileResponse(
                asset.file.open("rb"),
                as_attachment=not is_safe_inline,
                filename=asset.original_filename,
                content_type=asset.content_type,
            )
        if disposition:
            response["Content-Disposition"] = disposition
        response["Accept-Ranges"] = "bytes"
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response


class WorkflowStageViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = WorkflowStageSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return WorkflowStage.objects.filter(
            Q(book__owner=self.request.user) | Q(book__memberships__user=self.request.user)
        ).distinct()

    def _ensure_edit_access(self, instance):
        can_edit = instance.book.owner_id == self.request.user.id or BookMembership.objects.filter(
            book=instance.book, user=self.request.user, role=BookMembership.Role.EDITOR
        ).exists()
        if not can_edit:
            raise PermissionDenied("You cannot update this workflow.")

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        self._ensure_edit_access(instance)
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        self._ensure_edit_access(instance)
        return super().partial_update(request, *args, **kwargs)
