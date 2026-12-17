from django.contrib.auth import get_user_model, password_validation
from rest_framework import serializers

from .models import Book, BookMembership, BookRevision, Chapter, ChapterRevision, Note, WorkflowStage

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
        fields = ["id", "title", "description", "language", "status", "document", "revision_number", "expected_revision", "created_at", "updated_at"]
        read_only_fields = ["id", "revision_number", "created_at", "updated_at"]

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
