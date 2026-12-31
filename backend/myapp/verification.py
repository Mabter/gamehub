import secrets
from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.contrib.auth.forms import SetPasswordForm, UserCreationForm
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import MailCode

User = get_user_model()
TTL = timedelta(minutes=10)


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def digest(ticket, code):
    return salted_hmac("gamehub.mail", ticket + code, algorithm="sha256").hexdigest()


def deliver(email, code, purpose):
    title = "Смена пароля" if purpose == "reset" else "Подтверждение почты"
    message = EmailMultiAlternatives(
        f"GameHub · {title}",
        f"GameHub · {title}\nКод: {code}\nДействует 10 минут. Никому не сообщайте код.",
        to=[email],
    )
    message.attach_alternative(f"""
    <div style="background:#101016;padding:32px;font:16px Arial;color:#edeaff">
      <div style="max-width:460px;margin:auto;background:#201c32;padding:28px;border-radius:20px">
        <b style="color:#bba5ff;font-size:22px">✦ GameHub</b>
        <h2>{title}</h2><p>Введите код на сайте в течение 10 минут.</p>
        <div style="font:bold 32px monospace;letter-spacing:7px;color:#c5afff">{code}</div>
        <p>Если вы не запрашивали код, просто удалите письмо.</p>
      </div>
    </div>""", "text/html")
    if not message.send():
        raise OSError("Mail delivery failed")


def issue(request, purpose):
    try:
        email = forms.EmailField(max_length=254).clean(request.POST.get("email")).lower()
    except forms.ValidationError:
        return error("Введите корректный адрес почты.")
    now = timezone.now()
    ticket = secrets.token_hex(24)
    response = JsonResponse({"ticket": ticket, "preview": settings.MAIL_PREVIEW})
    key = "mail:" + str(request.META.get("REMOTE_ADDR"))
    cache.add(key, 0, 3600)
    if cache.incr(key) > 30:
        return error("Слишком много запросов. Попробуйте позже.", 429)
    accounts = User.objects.filter(email__iexact=email)
    account = None
    if purpose == "bind":
        account = request.user
        if not account.is_authenticated or account.email or not account.check_password(request.POST.get("password","")):
            return error("Проверьте текущий пароль и привязку почты.")
        if accounts.exists():
            return error("Этот адрес уже используется.")
    elif purpose == "reset":
        if accounts.count() != 1:
            return response
        account = accounts.first()
        if not account or not account.is_active or not account.has_usable_password():
            return response
    elif accounts.exists():
        return error("Этот адрес уже используется. Войдите или восстановите пароль.")
    code = f"{secrets.randbelow(1000000):06d}"
    MailCode.objects.filter(sent__lt=now-TTL).delete()
    try:
        with transaction.atomic():
            row = MailCode.objects.select_for_update().filter(email=email, purpose=purpose).first()
            if row and row.sent > now-timedelta(seconds=60):
                return error("Подождите минуту перед повторным запросом.", 429)
            MailCode.objects.update_or_create(email=email, purpose=purpose, defaults={
                "ticket": ticket, "digest": digest(ticket, code), "sent": now,
                "account": account, "attempts": 0,
                "reset_token": default_token_generator.make_token(account) if account else "",
            })
    except IntegrityError:
        return error("Повторите запрос через минуту.", 429)
    try:
        deliver(email, code, purpose)
    except OSError:
        MailCode.objects.filter(ticket=ticket).delete()
        return error("Не удалось отправить письмо. Проверьте настройки почты.", 503)
    return response


@transaction.atomic
def confirm(request):
    data = request.POST
    row = MailCode.objects.select_for_update().filter(ticket=data.get("ticket")).first()
    if not row or row.sent <= timezone.now()-TTL or row.attempts >= 5:
        return error("Код недействителен. Запросите новый.")
    if not constant_time_compare(row.digest, digest(row.ticket, data.get("code", ""))):
        row.attempts += 1
        row.save(update_fields=["attempts"])
        return error(f"Неверный код. Осталось попыток: {5-row.attempts}.")
    if row.purpose == "bind":
        if request.user.pk != row.account_id or request.user.email or not default_token_generator.check_token(request.user, row.reset_token):
            return error("Войдите заново и повторите привязку.")
        if User.objects.filter(email__iexact=row.email).exists():
            return error("Эта почта уже используется.")
        request.user.email = row.email
        request.user.save(update_fields=["email"])
        row.delete()
        return JsonResponse({"ok": True})
    if row.purpose == "register":
        if User.objects.filter(email__iexact=row.email).exists():
            return error("Эта почта уже используется.")
        form = UserCreationForm(data, instance=User(email=row.email))
    else:
        user = User.objects.select_for_update().filter(pk=row.account_id, is_active=True,
                                                       email__iexact=row.email).first()
        if not user or not default_token_generator.check_token(user, row.reset_token):
            return error("Запрос устарел. Запросите новый код.")
        form = SetPasswordForm(user, data)
    if not form.is_valid():
        return error(" ".join(str(e) for errors in form.errors.values() for e in errors))
    user = form.save()
    if row.purpose == "register":
        login(request, user)
    row.delete()
    return JsonResponse({"ok": True})
