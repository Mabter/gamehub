from django.test import TestCase

from django.contrib.auth import get_user_model

from .models import Game, Genre


class BlockedLoginTests(TestCase):
    def test_blocked_login_and_reactivation(self):
        credentials = {"username": "player", "password": "Maple-Game-394"}
        user = get_user_model().objects.create_user(**credentials, is_active=False)
        url = "/api/account/login/"
        wrong = self.client.post(url, {**credentials, "password": "wrong"})
        self.assertEqual(wrong.status_code, 400)
        self.assertNotIn("заблокирован", wrong.json()["error"])
        blocked = self.client.post(url, credentials)
        self.assertEqual(blocked.status_code, 403)
        self.assertIn("Ваш аккаунт заблокирован", blocked.json()["error"])
        self.assertNotIn("_auth_user_id", self.client.session)
        user.is_active = True
        user.save(update_fields=["is_active"])
        self.assertEqual(self.client.post(url, credentials).status_code, 200)
        self.assertEqual(self.client.session["_auth_user_id"], str(user.pk))


class CatalogTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="reader")
        self.game = Game.objects.create(
            title="Orbit", genre=Genre.objects.create(name="Puzzle"), price=10
        )
        self.url = f"/api/game/{self.game.pk}/"

    def catalog_game(self):
        return self.client.get("/api/catalog/").json()["games"][0]

    def test_library_is_personal(self):
        data = {"status": "playing", "favorite": "on"}
        self.assertEqual(self.client.post(self.url + "entry/", data).status_code, 401)
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url + "entry/", data).status_code, 200)
        game = self.catalog_game()
        self.assertEqual(game["status"], "playing")
        self.assertTrue(game["favorite"])
        self.client.logout()
        self.assertFalse(self.catalog_game()["favorite"])

    def test_only_latest_rating_counts(self):
        self.client.force_login(self.user)
        for rating in (2, 5):
            response = self.client.post(
                self.url + "review/", {"rating": rating, "text": "Updated"}
            )
            self.assertEqual(response.status_code, 200)
        game = self.catalog_game()
        self.assertEqual((game["votes"], game["score"]), (1, 5))
        reviews = self.client.get(self.url + "reviews/").json()["reviews"]
        self.assertEqual(len(reviews), 2)
        self.client.post(self.url + "remove/", {"id": reviews[0]["id"]})
        self.assertEqual(self.catalog_game()["score"], 2)

class MailCodeTests(TestCase):
    def issue(self, purpose, **extra):
        import re
        from django.core import mail
        result = self.client.post("/api/account/" + purpose + "/", {"email": "test@example.org", **extra})
        self.assertEqual(result.status_code, 200, result.content)
        message = mail.outbox[-1]
        code = re.search(r"[0-9]{6}", message.body)[0]
        self.assertIn(code, message.alternatives[0].content)
        return {"ticket": result.json()["ticket"], "code": code}

    def verify(self, **data):
        return self.client.post("/api/account/verify/", data)

    def test_registration_and_reset(self):
        data = self.issue("register")
        self.assertFalse(get_user_model().objects.exists())
        password = "River-maple-0417"
        result = self.verify(**data, username="fox", password1=password, password2=password)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(self.catalog_email(), "test@example.org")
        self.assertEqual(self.verify(**data).status_code, 400)
        self.client.logout()
        data = self.issue("reset")
        new = "other-Password-8026"
        result = self.verify(**data, new_password1=new, new_password2=new)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertTrue(self.client.login(username="fox", password=new))
        self.assertEqual(self.verify(**data).status_code, 400)

    def catalog_email(self):
        return self.client.get("/api/catalog/").json()["email"]

    def test_link_existing(self):
        user = get_user_model().objects.create_user(username="old", password="old-Pass-9210")
        self.client.force_login(user)
        data = self.issue("bind", password="old-Pass-9210")
        self.assertFalse(self.catalog_email())
        self.assertEqual(self.verify(**data).status_code, 200)
        self.assertEqual(self.catalog_email(), "test@example.org")

    def test_limits(self):
        from .models import MailCode
        from django.utils import timezone
        from datetime import timedelta
        data = self.issue("register")
        self.assertEqual(self.client.post("/api/account/register/", {"email":"test@example.org"}).status_code, 429)
        for n in range(5):
            self.assertEqual(self.verify(ticket=data["ticket"], code="invalid").status_code, 400)
        self.assertEqual(MailCode.objects.get().attempts, 5)
        self.assertIn("недействителен", self.verify(**data).json()["error"])
        MailCode.objects.update(sent=timezone.now()-timedelta(minutes=11), attempts=0)
        self.assertIn("недействителен", self.verify(**data).json()["error"])
        fresh = self.issue("register")
        self.assertNotEqual(data["ticket"], fresh["ticket"])
        self.assertEqual(self.verify(**data).status_code, 400)

class MemberTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create(username="owner", is_staff=True, is_superuser=True)
        self.member = User.objects.create(username="player")
        self.url = f"/api/member/{self.member.pk}/"
        self.data = {"staff":"1", "rights":"view_game,delete_game"}

    def test_staff_cannot_manage(self):
        self.client.force_login(self.member)
        self.assertNotIn("rights", self.client.get(self.url).json())
        self.assertEqual(self.client.post(self.url,self.data).status_code,403)
        staff = get_user_model().objects.create(username="staff",is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.post(self.url,self.data).status_code,403)

    def test_manage_game_access(self):
        from django.contrib.auth.models import Permission, Group
        extra = Permission.objects.get(content_type__app_label="myapp",codename="view_genre")
        self.member.user_permissions.add(extra)
        group = Group.objects.create(name="Editors")
        group.permissions.add(Permission.objects.get(codename="change_game"))
        self.member.groups.add(group)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.url).json()["inherited"], ["change_game"])
        self.assertEqual(self.client.post(self.url, self.data).status_code,200)
        player = get_user_model().objects.get(pk=self.member.pk)
        self.assertTrue(player.is_staff and player.has_perm("myapp.delete_game"))
        self.assertFalse(player.has_perm("myapp.add_game"))
        self.assertTrue(player.has_perm("myapp.view_genre"))
        self.assertEqual(self.client.post(self.url, {"staff":"0","rights":""}).status_code,200)
        player = get_user_model().objects.get(pk=self.member.pk)
        self.assertFalse(player.is_staff or player.has_perm("myapp.delete_game"))
        self.assertTrue(player.has_perm("myapp.change_game"))

    def test_reject_other_rights(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.url, {"staff":"1","rights":"change_user"}).status_code,400)
        self.assertEqual(self.client.post(f"/api/member/{self.owner.pk}/", self.data).status_code,403)

class SiteAccessTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import Permission
        self.permissions = Permission.objects.filter(content_type__app_label="myapp")
        self.actor = get_user_model().objects.create_user(username="moderator")
        self.other = get_user_model().objects.create_user(username="reader")
        self.client.force_login(self.actor)
        self.game = Game.objects.create(title="Test", genre=Genre.objects.create(name="Action"), price=5)
        self.path = f"/api/manage/game/{self.game.pk}/"
        self.fields = dict(title="New", genre=self.game.genre_id, price="12.00")

    def grant(self, name):
        self.actor.user_permissions.set(self.permissions.filter(codename=name))

    def test_only_delete(self):
        from .models import Comment, Entry
        Comment.objects.create(user=self.other,game=self.game,text="text",rating=5)
        Entry.objects.create(user=self.other,game=self.game,status="done")
        self.grant("delete_game")
        access=self.client.get("/api/catalog/").json()["access"]
        self.assertEqual(access["rights"], ["delete_game"])
        self.assertFalse(access["staff"])
        self.assertEqual(self.client.post("/api/manage/add/",self.fields).status_code,403)
        self.assertEqual(self.client.post(self.path+"edit/",self.fields).status_code,403)
        self.assertEqual(self.client.post(self.path+"delete/").status_code,400)
        self.assertEqual(self.client.post(self.path+"delete/",{"confirm":self.game.pk}).status_code,200)
        self.assertFalse(Game.objects.filter(pk=self.game.pk).exists())

    def test_separate_add_edit(self):
        self.grant("add_game")
        self.assertEqual(self.client.post("/api/manage/add/",self.fields).status_code,200)
        self.assertEqual(self.client.post(self.path+"edit/",self.fields).status_code,403)
        self.grant("change_game")
        self.assertEqual(self.client.post(self.path+"edit/",self.fields).status_code,200)
        self.assertEqual(self.client.post(self.path+"delete/",{"confirm":self.game.pk}).status_code,403)
        self.grant("view_game")
        self.assertEqual(self.client.post(self.path+"edit/",self.fields).status_code,403)

    def test_moderation(self):
        from .models import Comment, Entry
        comment=Comment.objects.create(user=self.other,game=self.game,text="text",rating=4)
        entry=Entry.objects.create(user=self.other,game=self.game,status="done")
        review=f"/api/game/{self.game.pk}/remove/"
        record=f"/api/manage/records/{entry.pk}/remove/"
        self.grant("delete_game")
        self.assertEqual(self.client.post(review,{"id":comment.pk}).status_code,403)
        self.assertEqual(self.client.get("/api/manage/records/").status_code,403)
        self.grant("delete_comment")
        self.assertEqual(self.client.post(review,{"id":comment.pk}).status_code,200)
        self.assertEqual(self.client.post(record).status_code,403)
        self.grant("delete_entry")
        self.assertEqual(len(self.client.get("/api/manage/records/").json()["records"]),1)
        self.assertEqual(self.client.post(record).status_code,200)

    def test_block(self):
        url=f"/api/member/{self.other.pk}/"
        self.grant("delete_game")
        self.assertEqual(self.client.post(url,{"active":"0"}).status_code,403)
        owner=get_user_model().objects.create(username="boss",is_superuser=True,is_staff=True)
        self.client.force_login(owner)
        self.assertEqual(self.client.post(url,{"active":"0"}).status_code,200)
        self.assertEqual(self.client.get("/api/community/").json()["access"]["blocked"][0]["id"], self.other.pk)
        self.assertEqual(self.client.post(url,{"active":"1"}).status_code,200)
        self.other.refresh_from_db()
        self.assertTrue(self.other.is_active)

