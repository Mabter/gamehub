from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.conf import settings

class Genre(models.Model):
    name = models.CharField(max_length=50)
    def __str__(self):
        return self.name

class Game(models.Model):
    title = models.CharField(max_length=200)
    genre = models.ForeignKey(Genre, on_delete=models.PROTECT, related_name="games")
    release_date = models.DateField(null=True, blank=True)
    cover = models.ImageField(upload_to="covers/", blank=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=9, decimal_places=2, validators=[MinValueValidator(0)])
    def __str__(self):
        return self.title

class Comment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='comments')
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name='comments')
    text = models.TextField(max_length=1000)
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    created_at = models.DateTimeField(auto_now_add=True)

class Entry(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    game = models.ForeignKey(Game, on_delete=models.CASCADE)
    status = models.CharField(max_length=10,choices=[("wish","Хочу"),("playing","Играю"),("done","Пройдено")],blank=True)
    favorite = models.BooleanField(default=False)
    class Meta:
        unique_together = ("user","game")

class Follow(models.Model):
    source = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name="following")
    target = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name="followers")
    class Meta:
        unique_together = ("source","target")

class Message(models.Model):
    source = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name="sent")
    target = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name="received")
    text = models.CharField(max_length=1000)
    seen = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

class MailCode(models.Model):
    email = models.EmailField()
    purpose = models.CharField(max_length=10)
    ticket = models.CharField(max_length=64, unique=True)
    digest = models.CharField(max_length=128)
    sent = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    account = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.CASCADE)
    reset_token = models.CharField(max_length=128, blank=True)

    class Meta:
        unique_together = ("email", "purpose")
