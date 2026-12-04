"""Test endpoint DRF /api-voting/v1/ yang dipakai aplikasi Flutter.

Memakai Client dengan enforce_csrf_checks=True supaya perilaku CSRF sama dengan
klien sesungguhnya (aplikasi mobile harus mengirim header X-CSRFToken).
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from recipe.models import Recipe
from .models import Bookmark, Vote
from .services import cast_vote

User = get_user_model()


class ApiTestBase(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="api-author", password="x")
        self.user = User.objects.create_user(username="api-user", password="x")
        self.recipe = Recipe.objects.create(title="Sup Sayur", author=self.author)
        self.api = Client(enforce_csrf_checks=True)

    def login_with_csrf(self):
        """Login lewat session, lalu ambil cookie csrftoken seperti klien mobile."""
        self.api.force_login(self.user)
        # Setiap response Django yang memanggil get_token() menyetel cookie csrftoken;
        # di proyek asli endpoint /api-authentication/v1/csrf/ yang melakukannya.
        self.api.cookies["csrftoken"] = "a" * 32
        return {"HTTP_X_CSRFTOKEN": "a" * 32}

    def vote_url(self):
        return reverse("api-voting:recipe-vote", args=[self.recipe.pk])

    def bookmark_url(self):
        return reverse("api-voting:recipe-bookmark", args=[self.recipe.pk])


class ApiVoteTests(ApiTestBase):
    def test_anonymous_can_read_score_only(self):
        cast_vote(self.author, self.recipe, 1)
        response = self.api.get(self.vote_url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"score": 1})

    def test_anonymous_post_is_rejected(self):
        response = self.api.post(self.vote_url(), {"value": 1}, content_type="application/json")
        self.assertIn(response.status_code, (401, 403))
        self.assertFalse(Vote.objects.exists())

    def test_post_without_csrf_header_is_403(self):
        self.api.force_login(self.user)
        response = self.api.post(self.vote_url(), {"value": 1}, content_type="application/json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Vote.objects.exists())

    def test_upvote_json_body(self):
        headers = self.login_with_csrf()
        response = self.api.post(
            self.vote_url(), {"value": 1}, content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(
            (data["score"], data["user_vote"], data["deleted"]), (1, 1, False),
        )

    def test_same_vote_twice_toggles_off_and_opposite_switches(self):
        headers = self.login_with_csrf()
        post = lambda v: self.api.post(  # noqa: E731
            self.vote_url(), {"value": v}, content_type="application/json", **headers,
        ).json()
        self.assertEqual(post(1)["user_vote"], 1)
        self.assertIsNone(post(1)["user_vote"])
        post(1)
        switched = post(-1)
        self.assertEqual((switched["score"], switched["user_vote"]), (-1, -1))

    def test_invalid_value_is_400(self):
        headers = self.login_with_csrf()
        for bad in (0, 2, "abc", None):
            response = self.api.post(
                self.vote_url(), {"value": bad}, content_type="application/json", **headers,
            )
            self.assertEqual(response.status_code, 400, bad)
            self.assertIn("value", response.json())

    def test_delete_removes_vote(self):
        headers = self.login_with_csrf()
        cast_vote(self.user, self.recipe, 1)
        response = self.api.delete(self.vote_url(), **headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["score"], 0)
        self.assertIsNone(response.json()["user_vote"])

    def test_unknown_recipe_is_404(self):
        headers = self.login_with_csrf()
        response = self.api.post(
            reverse("api-voting:recipe-vote", args=[9999]),
            {"value": 1}, content_type="application/json", **headers,
        )
        self.assertEqual(response.status_code, 404)

    def test_hundredth_downvote_deletes_community_recipe(self):
        for i in range(99):
            voter = User.objects.create(username=f"d{i}")
            cast_vote(voter, self.recipe, -1)
        headers = self.login_with_csrf()
        response = self.api.post(
            self.vote_url(), {"value": -1}, content_type="application/json", **headers,
        )
        self.assertTrue(response.json()["deleted"])
        self.assertFalse(Recipe.objects.filter(pk=self.recipe.pk).exists())


class ApiBookmarkTests(ApiTestBase):
    def test_anonymous_bookmark_status_rejected(self):
        self.assertIn(self.api.get(self.bookmark_url()).status_code, (401, 403))

    def test_get_status_does_not_modify(self):
        headers = self.login_with_csrf()
        data = self.api.get(self.bookmark_url(), **headers).json()
        self.assertEqual(data, {"bookmarked": False, "bookmark_count": 0})
        self.assertFalse(Bookmark.objects.exists())

    def test_post_toggles_and_get_reflects(self):
        headers = self.login_with_csrf()
        on = self.api.post(self.bookmark_url(), **headers).json()
        self.assertEqual(on, {"bookmarked": True, "bookmark_count": 1})
        self.assertTrue(self.api.get(self.bookmark_url(), **headers).json()["bookmarked"])
        off = self.api.post(self.bookmark_url(), **headers).json()
        self.assertEqual(off, {"bookmarked": False, "bookmark_count": 0})

    def test_post_without_csrf_is_403(self):
        self.api.force_login(self.user)
        self.assertEqual(self.api.post(self.bookmark_url()).status_code, 403)


class ApiBookmarkListTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.other = Recipe.objects.create(title="Gado-Gado", author=None)
        Bookmark.objects.create(user=self.user, recipe=self.recipe)
        Bookmark.objects.create(user=self.user, recipe=self.other)
        cast_vote(self.user, self.recipe, 1)
        self.url = reverse("api-voting:bookmark-list")

    def test_requires_login(self):
        self.assertIn(self.api.get(self.url).status_code, (401, 403))

    def test_payload_shape_matches_flutter_model(self):
        self.api.force_login(self.user)
        data = self.api.get(self.url).json()
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["filtered_count"], 2)
        self.assertEqual(
            set(data["pagination"]),
            {"page", "num_pages", "has_previous", "has_next"},
        )
        item = next(r for r in data["results"] if r["title"] == "Sup Sayur")
        for key in (
            "id", "recipe_id", "title", "saved_at", "source", "category", "image_url",
            "preparation_time", "cooking_time", "servings", "is_published",
            "votes", "viewed", "completed",
        ):
            self.assertIn(key, item)
        self.assertEqual(item["source"], "community")
        self.assertEqual(item["votes"]["user_vote"], 1)

    def test_filters(self):
        self.api.force_login(self.user)
        get = lambda **q: self.api.get(self.url, q).json()  # noqa: E731
        self.assertEqual([r["title"] for r in get(source="api")["results"]], ["Gado-Gado"])
        self.assertEqual([r["title"] for r in get(vote="up")["results"]], ["Sup Sayur"])
        self.assertEqual([r["title"] for r in get(q="gado")["results"]], ["Gado-Gado"])
        self.assertEqual([r["title"] for r in get(min_score="1")["results"]], ["Sup Sayur"])
        self.assertEqual(
            [r["title"] for r in get(sort="title")["results"]], ["Gado-Gado", "Sup Sayur"],
        )

    def test_clear_all_only_removes_own(self):
        other_user = User.objects.create_user(username="someone", password="x")
        Bookmark.objects.create(user=other_user, recipe=self.recipe)
        headers = self._csrf()
        response = self.api.delete(self.url, **headers)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(Bookmark.objects.filter(user=self.user).count(), 0)
        self.assertEqual(Bookmark.objects.filter(user=other_user).count(), 1)

    def _csrf(self):
        self.api.force_login(self.user)
        self.api.cookies["csrftoken"] = "a" * 32
        return {"HTTP_X_CSRFTOKEN": "a" * 32}
