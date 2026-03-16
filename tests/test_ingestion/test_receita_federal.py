"""
Tests for ReceitaFederalIngester.

- CNPJ normalization
- Canonical schema output
- Rate limit enforcement (semaphore=3)
- 404 → NOT_FOUND record (not exception)
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from nexus.ingestion.brazil.receita_federal import ReceitaFederalIngester, normalize_cnpj


# ── CNPJ normalization ────────────────────────────────────────────────────────

class TestCNPJNormalization:

    def test_formatted_cnpj(self):
        assert normalize_cnpj("12.345.678/0001-99") == "12345678000199"

    def test_unformatted_cnpj(self):
        assert normalize_cnpj("12345678000199") == "12345678000199"

    def test_short_cnpj_zero_padded(self):
        assert normalize_cnpj("1234567800019") == "01234567800019"

    def test_strips_spaces(self):
        assert normalize_cnpj("12 345 678 0001 99") == "12345678000199"

    def test_strips_dots_slash_dash(self):
        assert normalize_cnpj("12.345.678/0001-99") == "12345678000199"

    def test_all_zeros(self):
        assert normalize_cnpj("00000000000000") == "00000000000000"


# ── Canonical schema ──────────────────────────────────────────────────────────

REQUIRED_FIELDS = [
    "nexus_entity_id", "cnpj", "razao_social", "nome_fantasia",
    "cnae_principal", "cnaes_secundarios", "natureza_juridica",
    "situacao_cadastral", "data_situacao_cadastral", "data_abertura",
    "capital_social", "porte", "socios", "endereco", "telefones",
    "email", "source", "jurisdiction", "ingested_at",
]

MOCK_API_RESPONSE = {
    "cnpj": "12345678000199",
    "razao_social": "ACME COMERCIO LTDA",
    "nome_fantasia": "ACME",
    "cnae_fiscal": 4711301,
    "cnae_fiscal_secundario": [{"codigo": 4712100}],
    "natureza_juridica": {"codigo": "2062", "descricao": "Sociedade Empresária Limitada"},
    "descricao_situacao_cadastral": "ATIVA",
    "data_situacao_cadastral": "2010-01-01",
    "data_inicio_atividade": "2010-01-01",
    "capital_social": "100000.00",
    "porte": "05",
    "qsa": [
        {
            "cnpj_cpf_do_socio": "123.456.789-00",
            "nome_socio": "JOAO SILVA",
            "qualificacao_socio": {"codigo": "49", "descricao": "Sócio-Administrador"},
            "data_entrada_sociedade": "2010-01-01",
            "faixa_etaria": {"descricao": "41 a 50 anos"},
        }
    ],
    "logradouro": "RUA DAS FLORES",
    "numero": "100",
    "complemento": "",
    "bairro": "CENTRO",
    "municipio": "SAO PAULO",
    "uf": "SP",
    "cep": "01310100",
    "ddd_telefone_1": "11",
    "telefone_1": "33334444",
    "email": "contato@acme.com.br",
}


class TestReceitaFederalNormalize:

    def setup_method(self):
        self.ingester = ReceitaFederalIngester()

    def test_all_required_fields_present(self):
        result = self.ingester.normalize(MOCK_API_RESPONSE)
        for field in REQUIRED_FIELDS:
            assert field in result, f"Missing required field: {field}"

    def test_cnpj_normalized(self):
        result = self.ingester.normalize(MOCK_API_RESPONSE)
        assert result["cnpj"] == "12345678000199"

    def test_situacao_cadastral_uppercase(self):
        result = self.ingester.normalize(MOCK_API_RESPONSE)
        assert result["situacao_cadastral"] == "ATIVA"

    def test_cnae_principal_7digits(self):
        result = self.ingester.normalize(MOCK_API_RESPONSE)
        assert len(result["cnae_principal"]) == 7

    def test_socios_extracted(self):
        result = self.ingester.normalize(MOCK_API_RESPONSE)
        assert len(result["socios"]) == 1
        assert result["socios"][0]["nome_socio"] == "JOAO SILVA"

    def test_source_and_jurisdiction(self):
        result = self.ingester.normalize(MOCK_API_RESPONSE)
        assert result["source"] == "receita_federal"
        assert result["jurisdiction"] == "BR"

    def test_capital_social_float(self):
        result = self.ingester.normalize(MOCK_API_RESPONSE)
        assert isinstance(result["capital_social"], float)
        assert result["capital_social"] == 100000.0

    def test_telefone_formatted(self):
        result = self.ingester.normalize(MOCK_API_RESPONSE)
        assert "(11) 33334444" in result["telefones"]


# ── Rate limit ────────────────────────────────────────────────────────────────

class TestRateLimit:

    @pytest.mark.asyncio
    async def test_rate_limit_respected(self):
        """Semaphore(3) must prevent more than 3 concurrent requests."""
        ingester = ReceitaFederalIngester()
        assert ingester._semaphore._value == 3

        concurrent_peak = 0
        current_count = 0

        async def mock_fetch(cnpj: str, **kwargs):
            nonlocal concurrent_peak, current_count
            current_count += 1
            concurrent_peak = max(concurrent_peak, current_count)
            await asyncio.sleep(0.01)
            current_count -= 1
            return {"_not_found": True, "_cnpj": cnpj}

        ingester.fetch = mock_fetch
        cnpjs = [f"{i:014d}" for i in range(10)]
        results = []
        async for record in ingester.fetch_bulk(cnpjs):
            results.append(record)

        assert len(results) == 10
        assert concurrent_peak <= 3, f"Peak concurrency {concurrent_peak} exceeded semaphore limit 3"
        await ingester.close()


# ── 404 → NOT_FOUND ───────────────────────────────────────────────────────────

class TestNotFound:

    @pytest.mark.asyncio
    async def test_404_returns_not_found_record(self):
        ingester = ReceitaFederalIngester()
        mock_response = MagicMock()
        mock_response.status_code = 404

        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_response
            result = await ingester.fetch("12345678000199")

        normalized = ingester.normalize(result)
        assert normalized["situacao_cadastral"] == "NOT_FOUND"
        assert normalized["cnpj"] == "12345678000199"
        assert normalized["source"] == "receita_federal"
        await ingester.close()

    @pytest.mark.asyncio
    async def test_404_does_not_raise(self):
        ingester = ReceitaFederalIngester()
        mock_response = MagicMock()
        mock_response.status_code = 404

        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_response
            try:
                result = await ingester.fetch("00000000000000")
                normalized = ingester.normalize(result)
                assert normalized["situacao_cadastral"] == "NOT_FOUND"
            except Exception as exc:
                pytest.fail(f"404 raised an unexpected exception: {exc}")
        await ingester.close()
