
import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from rest_framework.authtoken.models import Token

User = get_user_model()


class AuthenticationAPITests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.base_url = "/api-authentication/v1/"

        self.username = "tester"
        self.password = "SandiTest!2026"

        self.user = User.objects.create_user(
            username=self.username,
            email="tester@example.com",
            password=self.password,
        )

    def post_json(self, endpoint, data, token=None):
        headers = {}

        if token is not None:
            headers["HTTP_AUTHORIZATION"] = f"Token {token}"

        return self.client.post(
            self.base_url + endpoint,
            data=json.dumps(data),
            content_type="application/json",
            **headers,
        )

    def obtain_token(self):
        response = self.post_json("auth/token/", {
            "username": self.username,
            "password": self.password,
        })

        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.json())

        return response.json()["token"]

    def register_data(self):
        return {
            "username": "userbaru",
            "email": "userbaru@example.com",
            "password1": "PasswordBaru!2026",
            "password2": "PasswordBaru!2026",
            "privacy_consent": True,
        }

    def test_register_success(self):
        response = self.post_json(
            "register/",
            self.register_data(),
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()["success"])
        self.assertTrue(
            User.objects.filter(username="userbaru").exists()
        )

    def test_register_without_consent(self):
        data = self.register_data()
        data.pop("privacy_consent")

        response = self.post_json("register/", data)

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])
        self.assertFalse(
            User.objects.filter(username="userbaru").exists()
        )

    def test_register_invalid_consent(self):
        data = self.register_data()
        data["privacy_consent"] = False

        response = self.post_json("register/", data)

        self.assertEqual(response.status_code, 400)

    def test_register_invalid_password(self):
        data = self.register_data()
        data["password2"] = "PasswordSalah!2026"

        response = self.post_json("register/", data)

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])

    def test_register_duplicate_email(self):
        data = self.register_data()
        data["email"] = "tester@example.com"

        response = self.post_json("register/", data)

        self.assertEqual(response.status_code, 400)

    def test_token_login_success(self):
        token = self.obtain_token()

        self.assertTrue(
            Token.objects.filter(
                user=self.user,
                key=token,
            ).exists()
        )

    def test_token_login_invalid(self):
        response = self.post_json("auth/token/", {
            "username": self.username,
            "password": "passwordsalah",
        })

        self.assertEqual(response.status_code, 400)
        self.assertNotIn("token", response.json())

    def test_token_login_without_csrf(self):
        response = self.post_json("auth/token/", {
            "username": self.username,
            "password": self.password,
        })

        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.json())

    def test_profile_without_token(self):
        response = self.client.get(
            self.base_url + "profile/"
        )

        self.assertEqual(response.status_code, 401)

    def test_profile_with_invalid_token(self):
        response = self.client.get(
            self.base_url + "profile/",
            HTTP_AUTHORIZATION="Token tokenyangsalah",
        )

        self.assertEqual(response.status_code, 401)

    def test_profile_with_session_only(self):
        self.client.force_login(self.user)

        response = self.client.get(
            self.base_url + "profile/"
        )

        self.assertEqual(response.status_code, 401)

    def test_profile_with_token(self):
        token = self.obtain_token()

        response = self.client.get(
            self.base_url + "profile/",
            HTTP_AUTHORIZATION=f"Token {token}",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["username"],
            self.username,
        )
        self.assertEqual(
            response.json()["email"],
            "tester@example.com",
        )

    def test_logout_without_token(self):
        response = self.post_json(
            "auth/logout/",
            {},
        )

        self.assertEqual(response.status_code, 401)

    def test_login_profile_logout(self):
        token = self.obtain_token()

        profile_response = self.client.get(
            self.base_url + "profile/",
            HTTP_AUTHORIZATION=f"Token {token}",
        )

        self.assertEqual(profile_response.status_code, 200)

        logout_response = self.post_json(
            "auth/logout/",
            {},
            token=token,
        )

        self.assertEqual(logout_response.status_code, 204)
        self.assertFalse(
            Token.objects.filter(key=token).exists()
        )

        after_logout = self.client.get(
            self.base_url + "profile/",
            HTTP_AUTHORIZATION=f"Token {token}",
        )

        self.assertEqual(after_logout.status_code, 401)
