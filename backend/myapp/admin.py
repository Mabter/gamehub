from django.contrib import admin
from .models import Game, Genre, Comment, Entry
admin.site.register([Game, Genre, Comment, Entry])
