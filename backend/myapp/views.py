import json
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.forms import AuthenticationForm
from .verification import issue, confirm
from django.db.models import Avg, Max, Count, Q
from django.forms import modelform_factory
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST, require_GET
from .models import Game, Comment, Entry, Genre
from .social import access
from django.views.decorators.cache import never_cache

ReviewForm = modelform_factory(Comment, fields=["rating", "text"])
EntryForm = modelform_factory(Entry, fields=["status", "favorite"])
GameForm = modelform_factory(Game, fields=["title", "genre", "release_date", "price", "description", "cover"])

def invalid(form):
    return JsonResponse({"error":" ".join(str(e) for errors in form.errors.values() for e in errors)},status=400)

@never_cache
@ensure_csrf_cookie
@require_GET
def catalog(request):
    latest = Comment.objects.values("game_id","user_id").annotate(last=Max("pk")).values("last")
    valid = Q(comments__pk__in=latest)
    games = Game.objects.select_related("genre").annotate(
        score=Avg("comments__rating",filter=valid), votes=Count("comments",filter=valid)
    ).order_by("-pk")
    entries = {}
    if request.user.is_authenticated:
        entries = {e.game_id:e for e in Entry.objects.filter(user=request.user)}
    result = []
    for g in games:
        e = entries.get(g.pk)
        result.append(dict(id=g.pk,title=g.title,genre=g.genre.name,genreId=g.genre_id,price=g.price,
            date=g.release_date,description=g.description,cover=g.cover.url if g.cover else "",
            score=round(g.score or 0,1),votes=g.votes,status=e.status if e else "",
            favorite=bool(e and e.favorite)))
    return JsonResponse(dict(user=request.user.get_username(),access=access(request.user),
                             genres=list(Genre.objects.order_by("name").values("id","name")),
                             email=getattr(request.user,"email",""),games=result))

@require_POST
def account(request,action):
    if action=="logout":
        logout(request)
    elif action in ("register", "reset", "bind"):
        return issue(request, action)
    elif action == "verify":
        return confirm(request)
    elif action == "login":
        form = AuthenticationForm(request,data=request.POST)
        if not form.is_valid():
            username = form.cleaned_data.get("username")
            password = form.cleaned_data.get("password")
            if username and password:
                blocked = get_user_model().objects.filter(username=username, is_active=False).first()
                if blocked and blocked.check_password(password):
                    return JsonResponse({
                        "error": "Ваш аккаунт заблокирован. Обратитесь к администратору."
                    }, status=403)
            return invalid(form)
        login(request,form.get_user())
    else:
        return JsonResponse({},status=404)
    return JsonResponse({"ok":True})

@require_POST
def update(request,pk,action):
    if not request.user.is_authenticated:
        return JsonResponse({"error":"Войдите в аккаунт"}, status=401)
    game = get_object_or_404(Game,pk=pk)
    if action=="entry":
        form=EntryForm(request.POST)
        if not form.is_valid():
            return invalid(form)
        Entry.objects.update_or_create(game=game,user=request.user,defaults=form.cleaned_data)
    elif action=="review":
        form=ReviewForm(request.POST)
        if not form.is_valid():
            return invalid(form)
        Comment.objects.create(game=game,user=request.user,**form.cleaned_data)
    elif action=="remove":
        comment = get_object_or_404(Comment,game=game,pk=request.POST.get("id"))
        if comment.user_id != request.user.pk and not request.user.has_perm("myapp.delete_comment"):
            return JsonResponse({"error":"Нет права удалять чужие отзывы."},status=403)
        comment.delete()
    else:
        return JsonResponse({},status=404)
    return JsonResponse({"ok":True})

@require_GET
def reviews(request,pk):
    comments=Comment.objects.filter(game_id=pk).select_related("user").order_by("-pk")
    return JsonResponse({"reviews":[dict(id=c.pk,author=c.user.username,mine=c.user_id==request.user.pk,
        rating=c.rating,text=c.text,date=c.created_at.date()) for c in comments]})


@require_POST
def manage_game(request, action, pk=None):
    permission = {"add":"add_game", "edit":"change_game", "delete":"delete_game"}.get(action)
    if not permission or not request.user.has_perm("myapp." + permission):
        return JsonResponse({"error":"Нет права на это действие."}, status=403)
    if (action == "add") != (pk is None):
        return JsonResponse({"error":"Неверный адрес."}, status=400)
    game = get_object_or_404(Game, pk=pk) if pk is not None else None
    if action == "delete":
        if request.POST.get("confirm") != str(pk):
            return JsonResponse({"error":"Подтвердите удаление игры."}, status=400)
        game.delete()
        return JsonResponse({"ok":True})
    form = GameForm(request.POST, request.FILES, instance=game)
    if not form.is_valid():
        return invalid(form)
    cover = request.FILES.get("cover")
    if cover and (cover.size > 8*1024*1024 or cover.image.format not in ("JPEG","PNG","WEBP")):
        return JsonResponse({"error":"Выберите JPG, PNG или WebP до 8 МБ."}, status=400)
    return JsonResponse({"id":form.save().pk})


@never_cache
@require_GET
def library_records(request):
    if not request.user.has_perm("myapp.delete_entry"):
        return JsonResponse({"error":"Нет доступа."}, status=403)
    records = Entry.objects.filter(Q(favorite=True)|~Q(status="")).order_by("-pk")
    return JsonResponse({"records":list(records.values("id","user__username","game__title"))})


@require_POST
def remove_record(request, pk):
    if not request.user.has_perm("myapp.delete_entry"):
        return JsonResponse({"error":"Нет доступа."}, status=403)
    get_object_or_404(Entry, pk=pk).delete()
    return JsonResponse({"ok":True})


