import pytest
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


class TestApiDocsEndpoints:
    def test_schema_endpoint_returns_200(self, api_client):
        response = api_client.get("/api/schema/")
        assert response.status_code == 200

    def test_swagger_ui_endpoint_returns_200(self, api_client):
        response = api_client.get("/api/docs/")
        assert response.status_code == 200

    def test_redoc_endpoint_returns_200(self, api_client):
        response = api_client.get("/api/redoc/")
        assert response.status_code == 200

    def test_schema_contains_known_api_paths(self, api_client):
        response = api_client.get("/api/schema/")
        assert response.status_code == 200
        # The schema is returned as YAML by default; check content as text
        content = response.content.decode("utf-8")
        assert "/api/v1/billing-accounts/" in content
        assert "/api/v1/invoices/generate" in content

    def test_schema_validates_successfully(self, api_client):
        from drf_spectacular.validation import validate_schema

        response = api_client.get("/api/schema/", HTTP_ACCEPT="application/json")
        assert response.status_code == 200
        schema = response.json()
        # validate_schema raises on error; a passing call means valid schema
        validate_schema(schema)
