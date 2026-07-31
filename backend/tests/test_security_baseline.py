"""Offline regression tests for deployment-safe configuration."""
from __future__ import annotations

import unittest

from pydantic import ValidationError

from app.core.config import Settings, parse_cors_origins


class SecurityBaselineTests(unittest.TestCase):
    def test_development_allows_empty_secret(self) -> None:
        settings = Settings(ENVIRONMENT="development", API_SECRET_KEY="", CORS_ORIGINS="")
        self.assertEqual(settings.API_SECRET_KEY, "")

    def test_production_requires_api_secret(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(ENVIRONMENT="production", API_SECRET_KEY="", CORS_ORIGINS="https://app.example")

    def test_production_rejects_empty_or_wildcard_cors(self) -> None:
        for origins in ("", "*", "https://app.example,*"):
            with self.subTest(origins=origins), self.assertRaises(ValidationError):
                Settings(ENVIRONMENT="production", API_SECRET_KEY="secret", CORS_ORIGINS=origins)

    def test_cors_parser_does_not_widen_empty_configuration(self) -> None:
        self.assertEqual(parse_cors_origins("  ,  "), [])
        self.assertEqual(parse_cors_origins("https://app.example, https://admin.example"), [
            "https://app.example", "https://admin.example",
        ])
