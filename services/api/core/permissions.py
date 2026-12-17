from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import BookMembership


class BookAccessPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if obj.owner_id == request.user.id:
            return True
        membership = BookMembership.objects.filter(book=obj, user=request.user).first()
        if not membership:
            return False
        if request.method in SAFE_METHODS:
            return True
        return membership.role == BookMembership.Role.EDITOR


class ChapterAccessPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if obj.book.owner_id == request.user.id:
            return True
        membership = BookMembership.objects.filter(book=obj.book, user=request.user).first()
        if not membership:
            return False
        if request.method in SAFE_METHODS:
            return True
        return membership.role == BookMembership.Role.EDITOR
