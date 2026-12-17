from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Book, BookMembership, BookRevision, Chapter, ChapterRevision


class AuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_registration_creates_user_and_password_hash(self):
        response = self.client.post("/api/auth/register/", {
            "username": "new-author",
            "email": "author@example.test",
            "password": "a-very-long-password-123",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(username="new-author")
        self.assertNotEqual(user.password, "a-very-long-password-123")
        self.assertTrue(user.check_password("a-very-long-password-123"))

    def test_registration_rejects_duplicate_email(self):
        user_model = get_user_model()
        user_model.objects.create_user(username="first", email="same@example.test", password="some-password-123")
        response = self.client.post("/api/auth/register/", {
            "username": "second",
            "email": "SAME@example.test",
            "password": "another-password-123",
        }, format="json")
        self.assertEqual(response.status_code, 400)


class BookPrivacyTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="author-one", email="owner@example.test", password="test-password-123")
        self.other = user_model.objects.create_user(username="author-two", email="other@example.test", password="test-password-123")
        self.book = Book.objects.create(owner=self.owner, title="Private manuscript")
        self.client = APIClient()

    def test_anonymous_user_cannot_list_books(self):
        response = self.client.get("/api/books/")
        self.assertEqual(response.status_code, 401)

    def test_users_only_see_their_own_books(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.get("/api/books/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_owner_can_read_book(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(f"/api/books/{self.book.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Private manuscript")

    def test_snapshots_are_marked_only_after_five_minutes_and_content_change(self):
        self.client.force_authenticate(user=self.owner)
        created = self.client.post("/api/books/", {"title": "Snapshot book"}, format="json")
        book_id = created.data["id"]
        first = BookRevision.objects.get(book_id=book_id, number=0)
        self.assertTrue(first.is_snapshot)
        with patch("core.views.timezone.now", return_value=first.created_at + timedelta(minutes=4)):
            self.client.patch(f"/api/books/{book_id}/", {
                "document": {"schemaVersion": 1, "blocks": [{"id": "p1", "type": "paragraph", "text": "first"}]},
                "expected_revision": 0,
            }, format="json")
        early = BookRevision.objects.get(book_id=book_id, number=1)
        self.assertFalse(early.is_snapshot)
        with patch("core.views.timezone.now", return_value=first.created_at + timedelta(minutes=6)):
            self.client.patch(f"/api/books/{book_id}/", {
                "document": {"schemaVersion": 1, "blocks": [{"id": "p2", "type": "paragraph", "text": "second"}]},
                "expected_revision": 1,
            }, format="json")
        later = BookRevision.objects.get(book_id=book_id, number=2)
        self.assertTrue(later.is_snapshot)

    def test_revision_integrity_endpoint_verifies_hash_chain(self):
        self.client.force_authenticate(user=self.owner)
        created = self.client.post("/api/books/", {"title": "Integrity book"}, format="json")
        book_id = created.data["id"]
        self.client.patch(f"/api/books/{book_id}/", {
            "title": "Updated integrity book", "expected_revision": 0,
        }, format="json")
        response = self.client.get(f"/api/books/{book_id}/integrity/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["valid"])
        self.assertEqual(response.data["revisions_checked"], 2)

    def test_revision_is_immutable(self):
        revision = BookRevision.objects.create(book=self.book, number=0, author=self.owner, document={}, content_hash="0" * 64)
        revision.document = {"changed": True}
        with self.assertRaises(ValueError):
            revision.save()
        with self.assertRaises(ValueError):
            revision.delete()

    def test_other_member_cannot_access_book(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.get(f"/api/books/{self.book.id}/")
        self.assertEqual(response.status_code, 404)

    def test_reader_cannot_change_chapter(self):
        chapter = Chapter.objects.create(book=self.book, title="Chapter one")
        BookMembership.objects.create(book=self.book, user=self.other, role=BookMembership.Role.READER)
        self.client.force_authenticate(user=self.other)
        read_response = self.client.get(f"/api/chapters/{chapter.id}/")
        self.assertEqual(read_response.status_code, 200)
        update_response = self.client.patch(f"/api/chapters/{chapter.id}/", {
            "title": "Tampered", "expected_revision": 0,
        }, format="json")
        self.assertEqual(update_response.status_code, 403)

    def test_book_create_bootstraps_workflow_and_revision(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post("/api/books/", {"title": "New book"}, format="json")
        self.assertEqual(response.status_code, 201)
        created = Book.objects.get(pk=response.data["id"])
        self.assertEqual(created.revisions.count(), 1)
        self.assertEqual(created.workflow_stages.count(), 9)

    def test_stale_book_update_returns_conflict(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(
            f"/api/books/{self.book.id}/",
            {"title": "New title", "expected_revision": 9},
            format="json",
        )
        self.assertEqual(response.status_code, 409)
        self.book.refresh_from_db()
        self.assertEqual(self.book.title, "Private manuscript")

    def test_revision_restore_creates_new_revision_without_rewriting_history(self):
        self.client.force_authenticate(user=self.owner)
        self.book.document = {"schemaVersion": 1, "blocks": [{"id": "a", "type": "paragraph", "text": "first"}]}
        self.book.save()
        first = BookRevision.objects.create(book=self.book, number=0, author=self.owner, document=self.book.document, content_hash="a" * 64)
        self.book.document = {"schemaVersion": 1, "blocks": [{"id": "b", "type": "paragraph", "text": "second"}]}
        self.book.revision_number = 1
        self.book.save()
        BookRevision.objects.create(book=self.book, number=1, author=self.owner, document=self.book.document, content_hash="b" * 64)
        response = self.client.post(f"/api/books/{self.book.id}/revisions/", {
            "revision_id": str(first.id), "expected_revision": 1,
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.book.refresh_from_db()
        self.assertEqual(self.book.revision_number, 2)
        self.assertEqual(self.book.document, first.document)
        self.assertEqual(self.book.revisions.count(), 3)

    def test_owner_can_add_and_remove_collaborator(self):
        self.client.force_authenticate(user=self.owner)
        added = self.client.post(f"/api/books/{self.book.id}/members/", {
            "username": self.other.username, "role": "editor",
        }, format="json")
        self.assertEqual(added.status_code, 201)
        self.assertEqual(added.data["role"], "editor")
        self.client.force_authenticate(user=self.other)
        book_read = self.client.get(f"/api/books/{self.book.id}/")
        self.assertEqual(book_read.status_code, 200)
        chapter_create = self.client.post("/api/chapters/", {
            "book": str(self.book.id), "title": "Collaborative chapter", "position": 0,
        }, format="json")
        self.assertEqual(chapter_create.status_code, 201)
        self.client.force_authenticate(user=self.owner)
        removed = self.client.delete(f"/api/books/{self.book.id}/members/{added.data['id']}/")
        self.assertEqual(removed.status_code, 204)
        self.client.force_authenticate(user=self.other)
        denied = self.client.get(f"/api/books/{self.book.id}/")
        self.assertEqual(denied.status_code, 404)

    def test_chapter_updates_create_immutable_revisions_and_detect_stale_writes(self):
        self.client.force_authenticate(user=self.owner)
        created = self.client.post("/api/chapters/", {
            "book": str(self.book.id), "title": "Chapter one", "position": 0,
        }, format="json")
        self.assertEqual(created.status_code, 201)
        chapter_id = created.data["id"]
        self.assertEqual(ChapterRevision.objects.filter(chapter_id=chapter_id).count(), 1)
        updated = self.client.patch(f"/api/chapters/{chapter_id}/", {
            "title": "Updated chapter", "expected_revision": 0,
        }, format="json")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["revision_number"], 1)
        stale = self.client.patch(f"/api/chapters/{chapter_id}/", {
            "title": "Stale edit", "expected_revision": 0,
        }, format="json")
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(ChapterRevision.objects.filter(chapter_id=chapter_id).count(), 2)

    def test_chapter_revision_restore_creates_new_revision(self):
        self.client.force_authenticate(user=self.owner)
        chapter = Chapter.objects.create(book=self.book, title="Restore chapter")
        first_document = {"schemaVersion": 1, "blocks": [{"id": "a", "type": "paragraph", "text": "old"}]}
        first = ChapterRevision.objects.create(chapter=chapter, number=0, author=self.owner, document=first_document, content_hash="a" * 64)
        chapter.document = {"schemaVersion": 1, "blocks": [{"id": "b", "type": "paragraph", "text": "new"}]}
        chapter.revision_number = 1
        chapter.save()
        ChapterRevision.objects.create(chapter=chapter, number=1, author=self.owner, document=chapter.document, content_hash="b" * 64)
        response = self.client.post(f"/api/chapters/{chapter.id}/revisions/", {
            "revision_id": str(first.id), "expected_revision": 1,
        }, format="json")
        self.assertEqual(response.status_code, 200)
        chapter.refresh_from_db()
        self.assertEqual(chapter.revision_number, 2)
        self.assertEqual(chapter.document, first_document)
        self.assertEqual(chapter.revisions.count(), 3)



class AssetAccessTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="asset-owner", email="asset-owner@example.test", password="test-password-123")
        self.collaborator = user_model.objects.create_user(username="asset-editor", email="asset-editor@example.test", password="test-password-123")
        self.outsider = user_model.objects.create_user(username="asset-outsider", email="asset-outsider@example.test", password="test-password-123")
        self.book = Book.objects.create(owner=self.owner, title="Media book")
        BookMembership.objects.create(book=self.book, user=self.collaborator, role=BookMembership.Role.EDITOR)
        self.client = APIClient()

    def test_asset_upload_is_private_and_available_to_book_collaborators(self):
        self.client.force_authenticate(user=self.owner)
        upload = SimpleUploadedFile("cover.png", b"\x89PNG\r\n\x1a\n" + b"storyloom-image-bytes", content_type="image/png")
        response = self.client.post("/api/assets/", {
            "book": str(self.book.id),
            "kind": "image",
            "file": upload,
        }, format="multipart")
        self.assertEqual(response.status_code, 201)
        asset_id = response.data["id"]
        self.assertEqual(response.data["file_name"], "cover.png")
        expected_bytes = b"\x89PNG\r\n\x1a\n" + b"storyloom-image-bytes"
        self.assertEqual(response.data["file_size"], len(expected_bytes))

        self.client.force_authenticate(user=self.collaborator)
        download = self.client.get(f"/api/assets/{asset_id}/download/")
        self.assertEqual(download.status_code, 200)
        self.assertEqual(b"".join(download.streaming_content), expected_bytes)
        partial = self.client.get(f"/api/assets/{asset_id}/download/", HTTP_RANGE="bytes=0-7")
        self.assertEqual(partial.status_code, 206)
        self.assertEqual(partial["Content-Range"], f"bytes 0-7/{len(expected_bytes)}")
        self.assertEqual(b"".join(partial.streaming_content), expected_bytes[:8])

        self.client.force_authenticate(user=self.outsider)
        denied = self.client.get(f"/api/assets/{asset_id}/download/")
        self.assertEqual(denied.status_code, 404)

    def test_asset_upload_rejects_unsupported_extensions(self):
        self.client.force_authenticate(user=self.owner)
        upload = SimpleUploadedFile("payload.exe", b"not-allowed", content_type="application/octet-stream")
        response = self.client.post("/api/assets/", {
            "book": str(self.book.id),
            "kind": "other",
            "file": upload,
        }, format="multipart")
        self.assertEqual(response.status_code, 400)



class AIWorkflowTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="ai-author", email="ai-author@example.test", password="test-password-123")
        self.book = Book.objects.create(
            owner=self.owner,
            title="AI manuscript",
            ai_processing_policy=Book.AIProcessingPolicy.TRUSTED_SERVER,
        )
        self.chapter = Chapter.objects.create(
            book=self.book,
            title="First chapter",
            document={"schemaVersion": 1, "direction": "auto", "blocks": [
                {"id": "p1", "type": "paragraph", "text": "A character enters a quiet city."},
            ]},
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)

    @patch("core.views.call_ai_service")
    def test_suggestion_is_saved_but_never_applied_automatically(self, call_ai):
        proposed = {"schemaVersion": 1, "direction": "auto", "blocks": [
            {"id": "p1", "type": "paragraph", "text": "A character enters a quiet city at dawn."},
        ]}
        call_ai.return_value = {
            "summary": "A small sensory detail could strengthen the opening.",
            "suggestions": [{"title": "Add atmosphere", "rationale": "Ground the scene.", "target_block_id": "p1", "proposed_text": "A character enters a quiet city at dawn."}],
            "proposed_document": proposed,
        }
        original = self.chapter.document.copy()
        response = self.client.post(f"/api/books/{self.book.id}/ai/suggest/", {
            "chapter_id": str(self.chapter.id),
            "instruction": "Suggest a more atmospheric opening.",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.chapter.refresh_from_db()
        self.assertEqual(self.chapter.document, original)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(response.data["source_revision"], 0)

    @patch("core.views.call_ai_service")
    def test_user_approval_applies_proposal_as_a_new_chapter_revision(self, call_ai):
        proposed = {"schemaVersion": 1, "direction": "auto", "blocks": [
            {"id": "p1", "type": "paragraph", "text": "A character enters a quiet city at dawn."},
        ]}
        call_ai.return_value = {
            "summary": "Improved atmosphere.",
            "suggestions": [{"title": "Add atmosphere", "rationale": "A dawn detail grounds the scene.", "target_block_id": "p1", "proposed_text": "A character enters a quiet city at dawn."}],
            "proposed_document": proposed,
        }
        response = self.client.post(f"/api/books/{self.book.id}/ai/suggest/", {
            "chapter_id": str(self.chapter.id), "instruction": "Improve the opening atmosphere.",
        }, format="json")
        proposal_id = response.data["id"]
        self.chapter.refresh_from_db()
        self.assertEqual(self.chapter.revision_number, 0)
        accepted = self.client.post(f"/api/books/{self.book.id}/ai/proposals/{proposal_id}/accept/", {}, format="json")
        self.assertEqual(accepted.status_code, 200)
        self.chapter.refresh_from_db()
        self.assertEqual(self.chapter.revision_number, 1)
        self.assertEqual(self.chapter.document, proposed)
        self.assertEqual(self.chapter.revisions.count(), 1)
        self.assertEqual(self.book.ai_proposals.get(pk=proposal_id).status, "accepted")

    @patch("core.views.call_ai_service")
    def test_stale_ai_proposal_cannot_overwrite_newer_chapter(self, call_ai):
        proposed = {"schemaVersion": 1, "direction": "auto", "blocks": [
            {"id": "p1", "type": "paragraph", "text": "AI rewrite"},
        ]}
        call_ai.return_value = {"summary": "Suggestion", "suggestions": [], "proposed_document": proposed}
        response = self.client.post(f"/api/books/{self.book.id}/ai/suggest/", {
            "chapter_id": str(self.chapter.id), "instruction": "Improve this paragraph.",
        }, format="json")
        proposal_id = response.data["id"]
        self.chapter.document = {"schemaVersion": 1, "direction": "auto", "blocks": [
            {"id": "p1", "type": "paragraph", "text": "Author's newer version"},
        ]}
        self.chapter.revision_number = 1
        self.chapter.save()
        accepted = self.client.post(f"/api/books/{self.book.id}/ai/proposals/{proposal_id}/accept/", {}, format="json")
        self.assertEqual(accepted.status_code, 409)
        self.chapter.refresh_from_db()
        self.assertEqual(self.chapter.document["blocks"][0]["text"], "Author's newer version")

    @patch("core.views.call_ai_service")
    def test_analysis_reports_are_persisted_and_comparable(self, call_ai):
        call_ai.side_effect = [
            {"scope": "chapter", "summary": "Initial report", "strengths": ["Voice"], "issues": [], "continuity_flags": [], "suggestions": ["Clarify setting"], "confidence": 0.8},
            {"scope": "chapter", "summary": "Updated report", "strengths": ["Voice", "Pacing"], "issues": [], "continuity_flags": [], "suggestions": [], "confidence": 0.9},
        ]
        payload = {"scope": "chapter", "chapter_id": str(self.chapter.id)}
        first = self.client.post(f"/api/books/{self.book.id}/ai/analyze/", payload, format="json")
        second = self.client.post(f"/api/books/{self.book.id}/ai/analyze/", payload, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        compared = self.client.get(
            f"/api/books/{self.book.id}/ai/reports/compare/",
            {"first": first.data["id"], "second": second.data["id"]},
        )
        self.assertEqual(compared.status_code, 200)
        self.assertIn("summary", compared.data["changed_sections"])
        self.assertIn("strengths", compared.data["changed_sections"])

    def test_editor_cannot_change_book_ai_processing_policy(self):
        self.book.ai_processing_policy = Book.AIProcessingPolicy.DEVICE_ONLY
        self.book.save()
        editor = get_user_model().objects.create_user(username="ai-editor", password="test-password-123")
        BookMembership.objects.create(book=self.book, user=editor, role=BookMembership.Role.EDITOR)
        self.client.force_authenticate(user=editor)
        response = self.client.patch(f"/api/books/{self.book.id}/", {
            "ai_processing_policy": "trusted_server", "expected_revision": 0,
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.book.refresh_from_db()
        self.assertEqual(self.book.ai_processing_policy, Book.AIProcessingPolicy.DEVICE_ONLY)

    def test_server_ai_requires_explicit_book_consent(self):
        self.book.ai_processing_policy = Book.AIProcessingPolicy.DEVICE_ONLY
        self.book.save()
        response = self.client.post(f"/api/books/{self.book.id}/ai/suggest/", {
            "chapter_id": str(self.chapter.id), "instruction": "Improve this paragraph.",
        }, format="json")
        self.assertEqual(response.status_code, 403)



class CommentAccessTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="comment-owner", password="test-password-123")
        self.commenter = user_model.objects.create_user(username="commenter", password="test-password-123")
        self.reader = user_model.objects.create_user(username="reader", password="test-password-123")
        self.editor = user_model.objects.create_user(username="comment-editor", password="test-password-123")
        self.book = Book.objects.create(owner=self.owner, title="Commented book")
        self.chapter = Chapter.objects.create(book=self.book, title="Chapter one")
        self.other_chapter = Chapter.objects.create(book=self.book, title="Chapter two", position=1)
        BookMembership.objects.create(book=self.book, user=self.commenter, role=BookMembership.Role.COMMENTER)
        BookMembership.objects.create(book=self.book, user=self.reader, role=BookMembership.Role.READER)
        BookMembership.objects.create(book=self.book, user=self.editor, role=BookMembership.Role.EDITOR)
        self.client = APIClient()

    def test_commenter_can_comment_and_reader_can_only_read(self):
        self.client.force_authenticate(user=self.commenter)
        created = self.client.post("/api/comments/", {
            "book": str(self.book.id), "chapter": str(self.chapter.id), "body": "This moment needs more detail.",
        }, format="json")
        self.assertEqual(created.status_code, 201)
        comment_id = created.data["id"]
        self.client.force_authenticate(user=self.reader)
        listing = self.client.get("/api/comments/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.data), 1)
        denied = self.client.post("/api/comments/", {
            "book": str(self.book.id), "chapter": str(self.chapter.id), "body": "Reader cannot comment.",
        }, format="json")
        self.assertEqual(denied.status_code, 403)
        self.client.force_authenticate(user=get_user_model().objects.get(pk=self.commenter.pk))
        reply = self.client.post("/api/comments/", {
            "book": str(self.book.id), "chapter": str(self.chapter.id),
            "parent": comment_id, "body": "I agree with this note.",
        }, format="json")
        self.assertEqual(reply.status_code, 201)
        cross_chapter_reply = self.client.post("/api/comments/", {
            "book": str(self.book.id), "chapter": str(self.other_chapter.id),
            "parent": comment_id, "body": "This reply belongs elsewhere.",
        }, format="json")
        self.assertEqual(cross_chapter_reply.status_code, 400)

    def test_only_editor_or_owner_can_resolve_comment(self):
        self.client.force_authenticate(user=self.commenter)
        created = self.client.post("/api/comments/", {
            "book": str(self.book.id), "chapter": str(self.chapter.id), "body": "Please review this.",
        }, format="json")
        comment_id = created.data["id"]
        denied = self.client.post(f"/api/comments/{comment_id}/resolve/", {}, format="json")
        self.assertEqual(denied.status_code, 403)
        self.client.force_authenticate(user=self.editor)
        resolved = self.client.post(f"/api/comments/{comment_id}/resolve/", {}, format="json")
        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(resolved.data["status"], "resolved")
