from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Book, BookMembership, Chapter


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
        self.client.force_authenticate(user=self.commenter)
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
