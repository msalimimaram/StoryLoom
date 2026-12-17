import hashlib
import mimetypes
import warnings
from pathlib import Path

from PIL import Image as PILImage

from django.contrib.auth import get_user_model, password_validation
from rest_framework import serializers

from .models import AIProposal, AIReport, Asset, Book, BookMembership, BookRevision, Chapter, ChapterRevision, Comment, ExportArtifact, Note, Publication, WorkflowStage

User = get_user_model()


class RegistrationSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, min_length=10, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]
        read_only_fields = ["id"]

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class BookSerializer(serializers.ModelSerializer):
    expected_revision = serializers.IntegerField(write_only=True, required=False, min_value=0)

    class Meta:
        model = Book
        fields = ["id", "owner_id", "title", "description", "language", "status", "ai_processing_policy", "document", "revision_number", "expected_revision", "created_at", "updated_at"]
        read_only_fields = ["id", "owner_id", "revision_number", "created_at", "updated_at"]

    def validate_document(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Document must be a JSON object.")
        if value and value.get("schemaVersion") not in (1,):
            raise serializers.ValidationError("Unsupported document schema version.")
        if value and not isinstance(value.get("blocks", []), list):
            raise serializers.ValidationError("Document blocks must be a list.")
        return value

    def validate(self, attrs):
        if self.instance and "expected_revision" not in attrs:
            raise serializers.ValidationError({"expected_revision": "This field is required when updating a book."})
        if self.instance and "ai_processing_policy" in attrs:
            request = self.context.get("request")
            if request and self.instance.owner_id != request.user.id:
                raise serializers.ValidationError({"ai_processing_policy": "Only the book owner can authorize server-side AI processing."})
        return attrs


class BookRevisionSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = BookRevision
        fields = ["id", "number", "author_username", "document", "content_hash", "previous_hash", "is_snapshot", "created_at"]
        read_only_fields = fields


class ChapterRevisionSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = ChapterRevision
        fields = ["id", "number", "author_username", "document", "content_hash", "previous_hash", "is_snapshot", "created_at"]
        read_only_fields = fields


class BookMembershipSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = BookMembership
        fields = ["id", "username", "email", "role", "created_at"]
        read_only_fields = fields


class ChapterSerializer(serializers.ModelSerializer):
    expected_revision = serializers.IntegerField(write_only=True, required=False, min_value=0)

    class Meta:
        model = Chapter
        fields = ["id", "book", "title", "summary", "position", "document", "revision_number", "expected_revision", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at", "book", "revision_number"]

    def validate_document(self, value):
        if not isinstance(value, dict) or value.get("schemaVersion") != 1 or not isinstance(value.get("blocks"), list):
            raise serializers.ValidationError("Chapter document must follow schema version 1.")
        return value

    def validate(self, attrs):
        if self.instance and "expected_revision" not in attrs:
            raise serializers.ValidationError({"expected_revision": "This field is required when updating a chapter."})
        return attrs


class NoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Note
        fields = ["id", "book", "chapter", "title", "body", "color", "pinned", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        book = attrs.get("book", getattr(self.instance, "book", None))
        chapter = attrs.get("chapter", getattr(self.instance, "chapter", None))
        if chapter and book and chapter.book_id != book.id:
            raise serializers.ValidationError({"chapter": "The selected chapter does not belong to this book."})
        if chapter and not book:
            attrs["book"] = chapter.book
        return attrs


class PublicationSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="owner.username", read_only=True)

    class Meta:
        model = Publication
        fields = ["id", "slug", "title", "description", "access_type", "price_minor", "currency", "is_listed", "author_username", "published_at", "updated_at"]
        read_only_fields = fields


class ExportArtifactSerializer(serializers.ModelSerializer):
    file_name = serializers.CharField(source="original_filename", read_only=True)

    class Meta:
        model = ExportArtifact
        fields = ["id", "file_format", "source_manifest", "file_name", "content_type", "file_size", "checksum", "created_at"]
        read_only_fields = fields


class CommentSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "book", "chapter", "parent", "block_id", "author_username", "body", "status", "created_at", "updated_at"]
        read_only_fields = ["id", "author_username", "status", "created_at", "updated_at"]

    def validate(self, attrs):
        if self.instance and any(field in attrs for field in ("book", "chapter", "parent")):
            raise serializers.ValidationError("A comment cannot be moved after it is created.")
        book = attrs.get("book", getattr(self.instance, "book", None))
        chapter = attrs.get("chapter", getattr(self.instance, "chapter", None))
        parent = attrs.get("parent")
        if parent:
            if parent.parent_id:
                raise serializers.ValidationError({"parent": "Replies can only be one level deep."})
            book = book or parent.book
            chapter = chapter if "chapter" in attrs else parent.chapter
            attrs.setdefault("book", book)
            if chapter:
                attrs.setdefault("chapter", chapter)
            if parent.book_id != book.id:
                raise serializers.ValidationError({"parent": "A reply must belong to the same book."})
            if parent.chapter_id != (chapter.id if chapter else None):
                raise serializers.ValidationError({"parent": "A reply must belong to the same chapter."})
        if chapter and book and chapter.book_id != book.id:
            raise serializers.ValidationError({"chapter": "The selected chapter does not belong to this book."})
        if chapter and not book:
            attrs["book"] = chapter.book
        return attrs


class AIProposalSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = AIProposal
        fields = ["id", "book", "chapter", "author_username", "source_revision", "result", "model_name", "status", "created_at", "resolved_at"]
        read_only_fields = fields


class AIReportSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = AIReport
        fields = ["id", "book", "chapter", "author_username", "scope", "source_revision", "source_manifest", "report", "model_name", "created_at"]
        read_only_fields = fields


class AssetSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True)
    file_name = serializers.CharField(source="original_filename", read_only=True)

    class Meta:
        model = Asset
        fields = ["id", "book", "chapter", "kind", "file", "file_name", "content_type", "file_size", "checksum", "created_at"]
        read_only_fields = ["id", "file_name", "content_type", "file_size", "checksum", "created_at"]

    def validate_file(self, uploaded):
        allowed_extensions = {
            ".png", ".jpg", ".jpeg", ".webp", ".gif",
            ".mp3", ".wav", ".ogg", ".m4a",
            ".mp4", ".webm",
            ".pdf", ".txt", ".md", ".csv",
        }
        extension = Path(uploaded.name).suffix.lower()
        if extension not in allowed_extensions:
            raise serializers.ValidationError("This file extension is not supported.")
        if uploaded.size == 0:
            raise serializers.ValidationError("Empty files cannot be uploaded.")
        if uploaded.size > 100 * 1024 * 1024:
            raise serializers.ValidationError("Files must be 100 MB or smaller.")

        header = uploaded.read(16)
        uploaded.seek(0)
        signatures = {
            ".png": header.startswith(b"\x89PNG\r\n\x1a\n"),
            ".jpg": header.startswith(b"\xff\xd8\xff"),
            ".jpeg": header.startswith(b"\xff\xd8\xff"),
            ".webp": len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP",
            ".gif": header.startswith((b"GIF87a", b"GIF89a")),
            ".wav": len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE",
            ".ogg": header.startswith(b"OggS"),
            ".m4a": len(header) >= 8 and header[4:8] == b"ftyp",
            ".mp4": len(header) >= 8 and header[4:8] == b"ftyp",
            ".webm": header.startswith(b"\x1a\x45\xdf\xa3"),
            ".pdf": header.startswith(b"%PDF-"),
        }
        if extension in signatures and not signatures[extension]:
            raise serializers.ValidationError("The file contents do not match the selected file type.")
        if extension in {".txt", ".md", ".csv"}:
            try:
                uploaded.read(8192).decode("utf-8")
            except UnicodeDecodeError:
                raise serializers.ValidationError("Text files must use UTF-8 encoding.")
            finally:
                uploaded.seek(0)
        if extension == ".mp3" and not (
            header.startswith(b"ID3") or (len(header) > 1 and header[0] == 0xFF and header[1] & 0xE0 == 0xE0)
        ):
            raise serializers.ValidationError("The file contents do not look like MP3 audio.")
        if extension in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", PILImage.DecompressionBombWarning)
                    image = PILImage.open(uploaded)
                    width, height = image.size
                    if width * height > 40_000_000:
                        raise serializers.ValidationError("Images may not exceed 40 megapixels.")
                    image.verify()
            except serializers.ValidationError:
                raise
            except (OSError, PILImage.UnidentifiedImageError, PILImage.DecompressionBombError, PILImage.DecompressionBombWarning):
                raise serializers.ValidationError("The image file is invalid or unsafe.")
            finally:
                uploaded.seek(0)
        return uploaded

    def validate(self, attrs):
        uploaded = attrs.get("file")
        kind = attrs.get("kind", Asset.Kind.OTHER)
        extension = Path(uploaded.name).suffix.lower() if uploaded else ""
        kind_extensions = {
            Asset.Kind.IMAGE: {".png", ".jpg", ".jpeg", ".webp", ".gif"},
            Asset.Kind.AUDIO: {".mp3", ".wav", ".ogg", ".m4a"},
            Asset.Kind.VIDEO: {".mp4", ".webm"},
            Asset.Kind.DOCUMENT: {".pdf", ".txt", ".md", ".csv"},
        }
        if kind in kind_extensions and extension not in kind_extensions[kind]:
            raise serializers.ValidationError({"file": "The file extension does not match the selected asset type."})
        book = attrs.get("book")
        chapter = attrs.get("chapter")
        if chapter and book and chapter.book_id != book.id:
            raise serializers.ValidationError({"chapter": "The selected chapter does not belong to this book."})
        if chapter and not book:
            attrs["book"] = chapter.book
        return attrs

    def create(self, validated_data):
        uploaded = validated_data["file"]
        digest = hashlib.sha256()
        for chunk in uploaded.chunks():
            digest.update(chunk)
        uploaded.seek(0)
        validated_data["original_filename"] = Path(uploaded.name).name[:255]
        validated_data["content_type"] = mimetypes.guess_type(uploaded.name)[0] or uploaded.content_type or "application/octet-stream"
        validated_data["file_size"] = uploaded.size
        validated_data["checksum"] = digest.hexdigest()
        return super().create(validated_data)


class WorkflowStageSerializer(serializers.ModelSerializer):
    book = serializers.UUIDField(source="book_id", read_only=True)

    class Meta:
        model = WorkflowStage
        fields = ["id", "book", "key", "title", "position", "status", "notes", "updated_at"]
        read_only_fields = ["id", "book", "key", "title", "position", "updated_at"]

    def validate_status(self, value):
        if value not in {"not_started", "in_progress", "completed", "blocked"}:
            raise serializers.ValidationError("Status must be not_started, in_progress, completed, or blocked.")
        return value
