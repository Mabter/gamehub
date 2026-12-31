from django.contrib.auth.models import User
from django.db.models import Q, F
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Message, Follow, Comment

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def community(request):
    me = request.user
    following = set(Follow.objects.filter(source=me).values_list("target_id",flat=True))
    followers = set(Follow.objects.filter(target=me).values_list("source_id",flat=True))
    unread = set(Message.objects.filter(target=me,seen=False).values_list("source_id",flat=True))
    people = [dict(id=u.pk,name=u.username,following=u.pk in following,friend=u.pk in following & followers,
                   unread=u.pk in unread) for u in User.objects.filter(is_active=True).exclude(pk=me.pk)]
    feed = Comment.objects.select_related("game","user").order_by("-pk")[:50]
    return Response(dict(access=access(me),people=people,feed=[dict(id=c.pk,author=c.user.username,game=c.game_id,
        text=c.text,rating=c.rating,date=c.created_at.date()) for c in feed]))

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def contact(request,pk):
    other=get_object_or_404(User.objects.filter(is_active=True).exclude(pk=request.user.pk),pk=pk)
    pair=dict(source=request.user,target=other)
    action=request.data.get("action")
    if action=="follow":
        Follow.objects.get_or_create(**pair)
    elif action=="unfollow":
        Follow.objects.filter(**pair).delete()
    elif action=="send":
        text=str(request.data.get("text","")).strip()
        if not 0<len(text)<=1000:
            return Response({"error":"Введите сообщение до 1000 символов"},status=400)
        Message.objects.create(**pair,text=text)
    elif action!="read":
        return Response(status=400)
    incoming=Q(source=other,target=request.user)
    Message.objects.filter(incoming,seen=False).update(seen=True)
    messages=Message.objects.filter(Q(**pair)|incoming).order_by("-id")[:100]
    return Response({"messages":[dict(id=m.pk,text=m.text,mine=m.source_id==request.user.pk) for m in reversed(list(messages))]})


# Only these individual Django permissions are editable from GameHub.
from django.contrib.auth.models import Permission
from django.db import transaction
from django.views.decorators.cache import never_cache

MANAGED = ("view_game", "add_game", "change_game", "delete_game",
           "delete_comment", "delete_entry")


def access(user):
    owner = user.is_superuser and user.is_staff
    result = dict(staff=user.is_staff, owner=owner,
                  rights=[key for key in MANAGED if user.has_perm("myapp." + key)])
    if owner:
        result["blocked"] = list(User.objects.filter(is_active=False, is_superuser=False)
                                 .values("id", name=F("username")))
    return result


@never_cache
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def member(request, pk):
    editing = request.method == "POST"
    owner = request.user.is_superuser and request.user.is_staff
    if editing and (not owner or request.user.pk == pk):
        return Response({"error": "Недостаточно прав."}, status=403)
    users = User.objects.all() if owner else User.objects.filter(is_active=True)
    if editing:
        users = users.select_for_update()
    other = get_object_or_404(users, pk=pk)
    can_manage = owner and not other.is_superuser and other.pk != request.user.pk
    if editing and not can_manage:
        return Response({"error": "Нельзя менять права этого аккаунта."}, status=403)
    if editing and set(request.data) == {"active"}:
        if request.data["active"] not in ("0", "1"):
            return Response({"error":"Некорректный статус."}, status=400)
        other.is_active = request.data["active"] == "1"
        other.save(update_fields=["is_active"])
        return Response({"ok": True})
    result = dict(name=other.username, active=other.is_active, joined=other.date_joined.date(),
                  reviews=other.comments.count(), manage=can_manage)
    if not can_manage:
        return Response(result)
    allowed = Permission.objects.filter(content_type__app_label="myapp", codename__in=MANAGED)
    direct = set(other.user_permissions.filter(pk__in=allowed).values_list("codename", flat=True))
    inherited = set(allowed.filter(group__user=other).values_list("codename", flat=True))
    if editing:
        staff = request.data.get("staff")
        rights = request.data.get("rights")
        if (staff not in ("0", "1") or not isinstance(rights, str)
                or set(request.data) != {"staff", "rights"}):
            return Response({"error": "Некорректные параметры доступа."}, status=400)
        selected = set(rights.split(",")) if rights else set()
        if not selected.issubset(MANAGED):
            return Response({"error": "Недопустимое разрешение."}, status=400)
        other.is_staff = staff == "1"
        other.save(update_fields=["is_staff"])
        other.user_permissions.remove(*allowed.filter(codename__in=direct-selected))
        other.user_permissions.add(*allowed.filter(codename__in=selected-direct))
        direct = selected
    result.update(staff=other.is_staff, rights=sorted(direct), inherited=sorted(inherited))
    return Response(result)
