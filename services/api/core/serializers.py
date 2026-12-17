from rest_framework import serializers
from .models import Book


class BookSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = ["id", "title", "description", "language", "status", "document", "revision_number", "created_at", "updated_at"]
        read_only_fields = ["id", "revision_number", "created_at", "updated_at"]

    def validate_document(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Document must be a JSON object.")
        if value and value.get("schemaVersion") not in (1,):
            raise serializers.ValidationError("Unsupported document schema version.")
        if value and not isinstance(value.get("blocks", []), list):
            raise serializers.ValidationError("Document blocks must be a list.")
        return value
