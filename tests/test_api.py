import os
import secrets
import time
import unittest
from datetime import date
from unittest import mock

import jwt
from fastapi.testclient import TestClient

from gridqueue.api import app, get_as_of
from gridqueue.auth import AuthConfigError, load_jwt_secret, mint_token

# Generated per test run so no signing key is committed.
SECRET = secrets.token_urlsafe(48)
QUESTION = {"question": "Substation West-42 upgrade cost and headroom"}


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


class TestApiAuth(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"JWT_SECRET": SECRET})
        self.env.start()
        app.dependency_overrides[get_as_of] = lambda: date(2026, 12, 7)
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.env.stop()

    def test_valid_planner_token_reads_authorized_documents(self):
        token = mint_token("u1", "ercot_west", "utility_planner", SECRET)
        resp = self.client.post("/v1/rag/query", json=QUESTION, headers=bearer(token))
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertFalse(body["abstained"])
        self.assertIn("ISO-2026-01#p1", body["citations"])
        self.assertNotIn("planner@utility.example", body["answer"])

    def test_missing_token_is_rejected(self):
        resp = self.client.post("/v1/rag/query", json=QUESTION)
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.headers.get("www-authenticate"), "Bearer")

    def test_identity_headers_without_token_are_ignored(self):
        headers = {"X-User-Id": "u1", "X-Tenant-Id": "ercot_west", "X-User-Role": "admin"}
        resp = self.client.post("/v1/rag/query", json=QUESTION, headers=headers)
        self.assertEqual(resp.status_code, 401)

    def test_bad_signature_is_rejected(self):
        token = mint_token("u1", "ercot_west", "utility_planner", secrets.token_urlsafe(48))
        resp = self.client.post("/v1/rag/query", json=QUESTION, headers=bearer(token))
        self.assertEqual(resp.status_code, 401)

    def test_expired_token_is_rejected(self):
        token = mint_token("u1", "ercot_west", "utility_planner", SECRET, ttl_seconds=-60)
        resp = self.client.post("/v1/rag/query", json=QUESTION, headers=bearer(token))
        self.assertEqual(resp.status_code, 401)
        self.assertIn("expired", resp.json()["detail"].lower())

    def test_token_without_exp_is_rejected(self):
        token = jwt.encode({"sub": "u1", "tenant_id": "ercot_west", "role": "utility_planner"}, SECRET, "HS256")
        resp = self.client.post("/v1/rag/query", json=QUESTION, headers=bearer(token))
        self.assertEqual(resp.status_code, 401)

    def test_unsigned_alg_none_token_is_rejected(self):
        payload = {"sub": "u1", "tenant_id": "ercot_west", "role": "admin", "exp": int(time.time()) + 600}
        token = jwt.encode(payload, None, algorithm="none")
        resp = self.client.post("/v1/rag/query", json=QUESTION, headers=bearer(token))
        self.assertEqual(resp.status_code, 401)

    def test_wrong_role_cannot_read_restricted_document(self):
        token = mint_token("u2", "ercot_west", "external_developer", SECRET)
        resp = self.client.post("/v1/rag/query", json=QUESTION, headers=bearer(token))
        self.assertEqual(resp.status_code, 200)
        citations = resp.json()["citations"]
        self.assertNotIn("ISO-2026-01#p1", citations)
        self.assertIn("PUB-2026-02#p1", citations)

    def test_unknown_role_claim_is_forbidden(self):
        token = mint_token("u3", "ercot_west", "superuser", SECRET)
        resp = self.client.post("/v1/rag/query", json=QUESTION, headers=bearer(token))
        self.assertEqual(resp.status_code, 403)

    def test_other_tenant_sees_nothing(self):
        token = mint_token("u4", "pjm_east", "admin", SECRET)
        resp = self.client.post("/v1/rag/query", json=QUESTION, headers=bearer(token))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["abstained"])

    def test_admin_token_reads_documents_that_list_admin(self):
        token = mint_token("a1", "ercot_west", "admin", SECRET)
        resp = self.client.post("/v1/rag/query", json=QUESTION, headers=bearer(token))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("ISO-2026-01#p1", resp.json()["citations"])


class TestApiSecretConfig(unittest.TestCase):
    def test_requests_rejected_when_secret_unset(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            client = TestClient(app)
            token = mint_token("u1", "ercot_west", "utility_planner", SECRET)
            resp = client.post("/v1/rag/query", json=QUESTION, headers=bearer(token))
            self.assertEqual(resp.status_code, 503)

    def test_app_refuses_to_start_when_secret_unset(self):
        with mock.patch.dict(os.environ, {}, clear=True), self.assertRaises(AuthConfigError), TestClient(app):
            pass

    def test_placeholder_and_short_secrets_are_refused(self):
        for value in ("change-me-in-production", "too-short"):
            with mock.patch.dict(os.environ, {"JWT_SECRET": value}), self.assertRaises(AuthConfigError):
                load_jwt_secret()


if __name__ == "__main__":
    unittest.main()
