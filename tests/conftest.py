"""Shared pytest fixtures for the NEXUS test suite."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture
def mock_kafka_producer():
    producer = MagicMock()
    producer.send = AsyncMock()
    return producer


@pytest.fixture
def mock_delta_writer():
    writer = MagicMock()
    writer.append = AsyncMock()
    return writer


@pytest.fixture
def mock_schema_validator():
    validator = MagicMock()
    validator.validate = MagicMock(return_value=True)
    return validator


@pytest.fixture
def sample_cnpj():
    return "12345678000199"


@pytest.fixture
def sample_nei():
    return "550e8400-e29b-41d4-a716-446655440000"
