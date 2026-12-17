import hashlib
import json
import os
import re
from datetime import timedelta

import httpx

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, JsonResponse, StreamingHttpResponse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_GET
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from .models import AIProposal, AIReport, Asset, AuditEvent, Book, BookMembership, BookRevision, Chapter, ChapterRevision, Comment, Entitlement, ExportArtifact, Note, Publication, WorkflowStage
from .permissions import BookAccessPermission, ChapterAccessPermission
from .exporters import asset_map, render_export
from .serializers import (
    AIProposalSerializer,
    AIReportSerializer,
    AssetSerializer,
    BookMembershipSerializer,
    BookRevisionSerializer,
    BookSerializer,
    ChapterRevisionSerializer,
    ChapterSerializer,
    CommentSerializer,
    ExportArtifactSerializer,
    NoteSerializer,
    PublicationSerializer,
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


class AIUserThrottle(UserRateThrottle):
    scope = "ai"


class AIServiceUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "The local StoryLoom AI service is unavailable."


class AIServiceFailure(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "The local AI model could not complete this request."


def call_ai_service(endpoint, payload):
    base_url = os.getenv("AI_SERVICE_URL", "").rstrip("/")
    if not base_url:
        raise AIServiceUnavailable()
    try:
        response = httpx.post(f"{base_url}/v1/{endpoint}", json=payload, timeout=190)
    except httpx.RequestError as exc:
        raise AIServiceUnavailable() from exc
    if response.status_code in {503, 504}:
        try:
            detail = response.json().get("detail", "Local model unavailable.")
        except ValueError:
            detail = "Local model unavailable."
        raise AIServiceUnavailable(detail=detail)
    if not response.is_success:
        raise AIServiceFailure(detail=response.text[:1000])
    try:
        return response.json()
    except ValueError as exc:
        raise AIServiceFailure(detail="AI service returned invalid JSON.") from exc


def record_chapter_revision(chapter, author):
    previous = chapter.revisions.order_by("-number").first()
    previous_hash = previous.content_hash if previous else ""
    document_changed = previous is None or previous.document != chapter.document
    last_snapshot = chapter.revisions.filter(is_snapshot=True).order_by("-number").first()
    is_snapshot = document_changed and (
        last_snapshot is None or timezone.now() - last_snapshot.created_at >= timedelta(minutes=5)
    )
    canonical = json.dumps(chapter.document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(f"{previous_hash}:{canonical}".encode("utf-8")).hexdigest()
    return ChapterRevision.objects.create(
        chapter=chapter,
        number=chapter.revision_number,
        author=author,
        document=chapter.document,
        content_hash=digest,
        previous_hash=previous_hash,
        is_snapshot=is_snapshot,
    )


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

    def _require_server_ai_consent(self, book):
        if book.ai_processing_policy not in {
            Book.AIProcessingPolicy.TRUSTED_SERVER,
            Book.AIProcessingPolicy.HYBRID,
        }:
            raise PermissionDenied(
                "Server-side AI processing is disabled for this book. Change its AI processing policy explicitly first."
            )

    @action(detail=True, methods=["post"], url_path="ai/suggest", throttle_classes=[AIUserThrottle])
    def ai_suggest(self, request, pk=None):
        book = self.get_object()
        self._require_server_ai_consent(book)
        chapter = book.chapters.filter(pk=request.data.get("chapter_id")).first()
        if chapter is None:
            raise ValidationError({"chapter_id": "Choose a chapter belonging to this book."})
        instruction = request.data.get("instruction", "")
        if not isinstance(instruction, str) or len(instruction.strip()) < 3 or len(instruction) > 4000:
            raise ValidationError({"instruction": "Provide an instruction between 3 and 4000 characters."})
        language = book.language.split("-")[0]
        if language not in {"fa", "en"}:
            language = "en"
        result = call_ai_service("suggest", {
            "book_id": str(book.id),
            "chapter_id": str(chapter.id),
            "language": language,
            "instruction": instruction,
            "document": chapter.document,
            "knowledge_query": request.data.get("knowledge_query"),
        })
        proposal = AIProposal.objects.create(
            book=book,
            chapter=chapter,
            author=request.user,
            source_revision=chapter.revision_number,
            result=result,
            model_name=os.getenv("AI_MODEL_NAME", "local-model"),
        )
        AuditEvent.objects.create(
            actor=request.user,
            book=book,
            event_type="ai.proposal_created",
            metadata={"proposal_id": str(proposal.id), "chapter_id": str(chapter.id), "source_revision": chapter.revision_number},
        )
        return Response(AIProposalSerializer(proposal).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="ai/analyze", throttle_classes=[AIUserThrottle])
    def ai_analyze(self, request, pk=None):
        book = self.get_object()
        self._require_server_ai_consent(book)
        scope = request.data.get("scope", "chapter")
        if scope not in {"chapter", "book"}:
            raise ValidationError({"scope": "Scope must be chapter or book."})
        chapter = None
        if scope == "chapter":
            chapter = book.chapters.filter(pk=request.data.get("chapter_id")).first()
            if chapter is None:
                raise ValidationError({"chapter_id": "Choose a chapter belonging to this book."})
            document = chapter.document
            source_revision = chapter.revision_number
            manifest = {"chapter_id": str(chapter.id), "chapter_revision": chapter.revision_number}
        else:
            chapters = list(book.chapters.all())
            blocks = list(book.document.get("blocks", [])) if isinstance(book.document, dict) else []
            manifest = {
                "book_revision": book.revision_number,
                "chapters": [{"id": str(item.id), "revision": item.revision_number} for item in chapters],
            }
            for item in chapters:
                blocks.append({"id": f"chapter-{item.id}", "type": "heading", "text": item.title})
                blocks.extend(item.document.get("blocks", []))
            document = {"schemaVersion": 1, "direction": "auto", "blocks": blocks}
            source_revision = book.revision_number
        language = book.language.split("-")[0]
        if language not in {"fa", "en"}:
            language = "en"
        result = call_ai_service("analyze", {
            "book_id": str(book.id),
            "chapter_id": str(chapter.id) if chapter else None,
            "scope": scope,
            "language": language,
            "document": document,
            "knowledge_query": request.data.get("knowledge_query"),
        })
        report = AIReport.objects.create(
            book=book,
            chapter=chapter,
            author=request.user,
            scope=scope,
            source_revision=source_revision,
            source_manifest=manifest,
            report=result,
            model_name=os.getenv("AI_MODEL_NAME", "local-model"),
        )
        AuditEvent.objects.create(
            actor=request.user,
            book=book,
            event_type="ai.report_created",
            metadata={"report_id": str(report.id), "scope": scope, "source_manifest": manifest},
        )
        return Response(AIReportSerializer(report).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="publication")
    def publication_details(self, request, pk=None):
        book = self.get_object()
        publication = getattr(book, "publication", None)
        if publication is None:
            return Response(None)
        return Response(PublicationSerializer(publication).data)

    @action(detail=True, methods=["post"], url_path="publish")
    def publish_book(self, request, pk=None):
        book = self.get_object()
        if book.owner_id != request.user.id:
            raise PermissionDenied("Only the book owner can publish this work.")
        raw_slug = request.data.get("slug") or slugify(book.title)
        if not isinstance(raw_slug, str):
            raise ValidationError({"slug": "Slug must be text."})
        slug = slugify(raw_slug)
        if not slug or slug != raw_slug or len(slug) > 180:
            raise ValidationError({"slug": "Provide a URL-safe slug of at most 180 characters."})
        if Publication.objects.filter(slug=slug).exclude(book=book).exists():
            raise ValidationError({"slug": "This publication address is already in use."})
        title = request.data.get("title") or book.title
        description = request.data.get("description", book.description)
        if not isinstance(title, str) or not title.strip() or len(title) > 240:
            raise ValidationError({"title": "Publication title must be between 1 and 240 characters."})
        if not isinstance(description, str):
            raise ValidationError({"description": "Description must be text."})
        access_type = request.data.get("access_type", Publication.AccessType.FREE)
        if access_type not in Publication.AccessType.values:
            raise ValidationError({"access_type": "Choose free, paid, or subscription."})
        try:
            price_minor = int(request.data.get("price_minor", 0))
        except (TypeError, ValueError):
            raise ValidationError({"price_minor": "Price must be an integer in minor currency units."})
        if price_minor < 0 or (access_type == Publication.AccessType.FREE and price_minor != 0) or (access_type != Publication.AccessType.FREE and price_minor <= 0):
            raise ValidationError({"price_minor": "Free works must have a zero price; paid/subscription works need a positive price."})
        currency = str(request.data.get("currency", "USD")).upper()
        if not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValidationError({"currency": "Currency must be a three-letter ISO code."})
        with transaction.atomic():
            publication, _ = Publication.objects.update_or_create(
                book=book,
                defaults={
                    "owner": request.user,
                    "slug": slug,
                    "title": title.strip(),
                    "description": description,
                    "access_type": access_type,
                    "price_minor": price_minor,
                    "currency": currency,
                    "is_listed": True,
                },
            )
            if book.status != Book.Status.PUBLISHED:
                book.status = Book.Status.PUBLISHED
                book.revision_number += 1
                book.save(update_fields=["status", "revision_number", "updated_at"])
                self._record_revision(book)
            AuditEvent.objects.create(
                actor=request.user,
                book=book,
                event_type="book.published",
                metadata={"publication_id": str(publication.id), "slug": slug, "access_type": access_type},
            )
        return Response(PublicationSerializer(publication).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="unpublish")
    def unpublish_book(self, request, pk=None):
        book = self.get_object()
        if book.owner_id != request.user.id:
            raise PermissionDenied("Only the book owner can unpublish this work.")
        publication = getattr(book, "publication", None)
        if publication is None:
            raise ValidationError({"publication": "This book has not been published."})
        with transaction.atomic():
            publication.is_listed = False
            publication.save(update_fields=["is_listed", "updated_at"])
            if book.status != Book.Status.PRIVATE:
                book.status = Book.Status.PRIVATE
                book.revision_number += 1
                book.save(update_fields=["status", "revision_number", "updated_at"])
                self._record_revision(book)
            AuditEvent.objects.create(actor=request.user, book=book, event_type="book.unpublished")
        return Response(PublicationSerializer(publication).data)

    @action(detail=True, methods=["get", "post"], url_path="exports")
    def exports(self, request, pk=None):
        book = self.get_object()
        if request.method == "GET":
            artifacts = book.exports.all()
            return Response(ExportArtifactSerializer(artifacts, many=True).data)
        file_format = request.data.get("format")
        if file_format not in {"md", "docx", "pdf", "epub"}:
            raise ValidationError({"format": "Choose md, docx, pdf, or epub."})
        assets = asset_map(book)
        payload, content_type, extension = render_export(book, file_format, assets)
        chapter_manifest = [
            {"chapter_id": str(chapter.id), "revision": chapter.revision_number}
            for chapter in book.chapters.all()
        ]
        manifest = {
            "book_id": str(book.id),
            "book_revision": book.revision_number,
            "chapters": chapter_manifest,
        }
        base_name = slugify(book.title)[:72] or "storyloom-book"
        filename = f"{base_name}.{extension}"
        artifact = ExportArtifact(
            book=book,
            owner=request.user,
            file_format=file_format,
            source_manifest=manifest,
            original_filename=filename,
            content_type=content_type,
            file_size=len(payload),
            checksum=hashlib.sha256(payload).hexdigest(),
        )
        artifact.file.save(filename, ContentFile(payload), save=False)
        artifact.save()
        AuditEvent.objects.create(
            actor=request.user,
            book=book,
            event_type="book.exported",
            metadata={"export_id": str(artifact.id), "format": file_format, "source_manifest": manifest},
        )
        return Response(ExportArtifactSerializer(artifact).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path=r"exports/(?P<artifact_id>[^/.]+)/download")
    def download_export(self, request, pk=None, artifact_id=None):
        book = self.get_object()
        artifact = book.exports.filter(pk=artifact_id).first()
        if artifact is None:
            raise NotFound("Export artifact not found.")
        response = FileResponse(
            artifact.file.open("rb"),
            as_attachment=True,
            filename=artifact.original_filename,
            content_type=artifact.content_type,
        )
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response

    @action(detail=True, methods=["get"], url_path="ai/reports")
    def ai_reports(self, request, pk=None):
        book = self.get_object()
        reports = book.ai_reports.select_related("author").all()
        return Response(AIReportSerializer(reports, many=True).data)

    @action(detail=True, methods=["get"], url_path="ai/reports/compare")
    def compare_ai_reports(self, request, pk=None):
        book = self.get_object()
        first_id = request.query_params.get("first")
        second_id = request.query_params.get("second")
        if not first_id or not second_id:
            raise ValidationError({"detail": "Provide first and second report IDs."})
        first = book.ai_reports.filter(pk=first_id).first()
        second = book.ai_reports.filter(pk=second_id).first()
        if first is None or second is None:
            raise ValidationError({"detail": "Both reports must belong to this book."})
        keys = set(first.report) | set(second.report)
        changed = sorted(key for key in keys if first.report.get(key) != second.report.get(key))
        return Response({
            "first": AIReportSerializer(first).data,
            "second": AIReportSerializer(second).data,
            "changed_sections": changed,
        })

    @action(detail=True, methods=["get"], url_path="ai/proposals")
    def ai_proposals(self, request, pk=None):
        book = self.get_object()
        proposals = book.ai_proposals.select_related("author", "chapter").all()
        return Response(AIProposalSerializer(proposals, many=True).data)

    @action(detail=True, methods=["post"], url_path=r"ai/proposals/(?P<proposal_id>[^/.]+)/accept")
    def accept_ai_proposal(self, request, pk=None, proposal_id=None):
        book = self.get_object()
        proposal = book.ai_proposals.filter(pk=proposal_id, status=AIProposal.Status.PENDING).first()
        if proposal is None or proposal.chapter_id is None:
            raise ValidationError({"proposal_id": "Pending chapter proposal was not found."})
        proposed_document = proposal.result.get("proposed_document")
        if (
            not isinstance(proposed_document, dict)
            or proposed_document.get("schemaVersion") != 1
            or not isinstance(proposed_document.get("blocks"), list)
        ):
            raise ValidationError({"proposal": "This proposal does not contain an applicable document."})
        with transaction.atomic():
            chapter = Chapter.objects.select_for_update().get(pk=proposal.chapter_id, book=book)
            if chapter.revision_number != proposal.source_revision:
                raise RevisionConflict()
            chapter.document = proposed_document
            chapter.revision_number += 1
            chapter.save(update_fields=["document", "revision_number", "updated_at"])
            record_chapter_revision(chapter, request.user)
            Book.objects.filter(pk=book.pk).update(updated_at=chapter.updated_at)
            proposal.status = AIProposal.Status.ACCEPTED
            proposal.resolved_at = timezone.now()
            proposal.save(update_fields=["status", "resolved_at"])
            AuditEvent.objects.create(
                actor=request.user,
                book=book,
                event_type="ai.proposal_accepted",
                metadata={"proposal_id": str(proposal.id), "chapter_id": str(chapter.id), "revision": chapter.revision_number},
            )
        return Response(ChapterSerializer(chapter).data)

    @action(detail=True, methods=["post"], url_path=r"ai/proposals/(?P<proposal_id>[^/.]+)/reject")
    def reject_ai_proposal(self, request, pk=None, proposal_id=None):
        book = self.get_object()
        proposal = book.ai_proposals.filter(pk=proposal_id, status=AIProposal.Status.PENDING).first()
        if proposal is None:
            raise ValidationError({"proposal_id": "Pending proposal was not found."})
        proposal.status = AIProposal.Status.REJECTED
        proposal.resolved_at = timezone.now()
        proposal.save(update_fields=["status", "resolved_at"])
        AuditEvent.objects.create(
            actor=request.user,
            book=book,
            event_type="ai.proposal_rejected",
            metadata={"proposal_id": str(proposal.id)},
        )
        return Response(AIProposalSerializer(proposal).data)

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

    @action(detail=True, methods=["get"], url_path="integrity")
    def integrity(self, request, pk=None):
        chapter = self.get_object()
        previous_hash = ""
        broken = []
        revisions = chapter.revisions.order_by("number")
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
            "latest_revision": chapter.revision_number,
        })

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
        return record_chapter_revision(chapter, self.request.user)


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


class CommentViewSet(viewsets.ModelViewSet):
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return Comment.objects.filter(
            Q(book__owner=self.request.user) | Q(book__memberships__user=self.request.user)
        ).select_related("author", "book", "chapter").distinct()

    def perform_create(self, serializer):
        book = serializer.validated_data.get("book")
        chapter = serializer.validated_data.get("chapter")
        if book is None and chapter is not None:
            book = chapter.book
        if book is None:
            raise ValidationError({"book": "A comment must belong to a book."})
        can_comment = book.owner_id == self.request.user.id or BookMembership.objects.filter(
            book=book,
            user=self.request.user,
            role__in=[BookMembership.Role.EDITOR, BookMembership.Role.COMMENTER],
        ).exists()
        if not can_comment:
            raise PermissionDenied("Your book role does not allow commenting.")
        comment = serializer.save(author=self.request.user, book=book)
        AuditEvent.objects.create(
            actor=self.request.user,
            book=book,
            event_type="comment.created",
            metadata={"comment_id": str(comment.id), "chapter_id": str(chapter.id) if chapter else None},
        )

    def perform_update(self, serializer):
        comment = serializer.instance
        if comment.author_id != self.request.user.id and comment.book.owner_id != self.request.user.id:
            raise PermissionDenied("Only the comment author or book owner can edit this comment.")
        if "parent" in serializer.validated_data:
            raise ValidationError({"parent": "A comment cannot be moved after it is created."})
        serializer.save()

    def perform_destroy(self, instance):
        if instance.author_id != self.request.user.id and instance.book.owner_id != self.request.user.id:
            raise PermissionDenied("Only the comment author or book owner can delete this comment.")
        instance.delete()

    @action(detail=True, methods=["post"], url_path="resolve")
    def resolve(self, request, pk=None):
        comment = self.get_object()
        can_resolve = comment.book.owner_id == request.user.id or BookMembership.objects.filter(
            book=comment.book, user=request.user, role=BookMembership.Role.EDITOR
        ).exists()
        if not can_resolve:
            raise PermissionDenied("Only the book owner or an editor can resolve comments.")
        comment.status = Comment.Status.RESOLVED
        comment.save(update_fields=["status", "updated_at"])
        AuditEvent.objects.create(
            actor=request.user,
            book=comment.book,
            event_type="comment.resolved",
            metadata={"comment_id": str(comment.id)},
        )
        return Response(CommentSerializer(comment).data)


class AssetViewSet(viewsets.ModelViewSet):
    serializer_class = AssetSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_permissions(self):
        if self.action in {"list", "retrieve", "download"}:
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        public_free = Q(
            book__status=Book.Status.PUBLISHED,
            book__publication__is_listed=True,
            book__publication__access_type=Publication.AccessType.FREE,
        )
        user = self.request.user
        if not user.is_authenticated:
            return Asset.objects.filter(public_free).distinct()
        now = timezone.now()
        entitled = (
            Q(book__status=Book.Status.PUBLISHED, book__publication__is_listed=True)
            & Q(book__publication__entitlements__user=user, book__publication__entitlements__starts_at__lte=now)
            & (
                Q(book__publication__entitlements__expires_at__isnull=True)
                | Q(book__publication__entitlements__expires_at__gt=now)
            )
        )
        return Asset.objects.filter(
            Q(owner=user) | Q(book__owner=user) | Q(book__memberships__user=user) | public_free | entitled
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



class PublicPublicationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PublicationSerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"

    def get_queryset(self):
        return Publication.objects.filter(
            is_listed=True,
            book__status=Book.Status.PUBLISHED,
        ).select_related("book", "owner")

    def retrieve(self, request, *args, **kwargs):
        publication = self.get_object()
        data = PublicationSerializer(publication).data
        book = publication.book
        has_access = publication.access_type == Publication.AccessType.FREE
        if request.user.is_authenticated:
            has_access = has_access or book.owner_id == request.user.id
            if not has_access:
                now = timezone.now()
                has_access = Entitlement.objects.filter(
                    publication=publication,
                    user=request.user,
                    starts_at__lte=now,
                ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now)).exists()
        if has_access:
            data["locked"] = False
            data["content"] = {
                "book_document": book.document,
                "chapters": [
                    {
                        "id": str(chapter.id),
                        "title": chapter.title,
                        "position": chapter.position,
                        "document": chapter.document,
                        "revision_number": chapter.revision_number,
                    }
                    for chapter in book.chapters.all()
                ],
            }
        else:
            first_chapter = book.chapters.first()
            preview_blocks = []
            if first_chapter and isinstance(first_chapter.document, dict):
                preview_blocks = [
                    block for block in first_chapter.document.get("blocks", [])
                    if block.get("type") in {"paragraph", "heading", "quote"}
                ][:2]
            data["locked"] = True
            data["preview"] = {
                "description": book.description,
                "chapter_title": first_chapter.title if first_chapter else None,
                "sample_blocks": preview_blocks,
            }
        return Response(data)
