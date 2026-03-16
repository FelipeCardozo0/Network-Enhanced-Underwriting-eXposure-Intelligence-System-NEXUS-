"""
Tests for ABS Prepayment Models.

- PSA 100 month 30 CPR = 6%
- PSA 200 doubles all CPRs
- CPR ↔ SMM roundtrip
"""

from __future__ import annotations

import numpy as np
import pytest

from nexus.abs.prepayment import PrepaymentModel, PrepaymentAssumptions


class TestPSAModel:

    def setup_method(self):
        self.model = PrepaymentModel()

    def test_psa_100_month30_cpr_6pct(self):
        """At 100 PSA, the CPR at month 30 should equal 6%."""
        smms = self.model.psa_model(n_months=36, psa_speed=100.0)
        # Convert month-30 SMM back to CPR
        month30_smm = smms[29]   # 0-indexed
        month30_cpr = self.model.smm_to_cpr(month30_smm)
        assert abs(month30_cpr - 0.06) < 1e-6, (
            f"At 100 PSA, month 30 CPR should be 6%, got {month30_cpr:.6f}"
        )

    def test_psa_200_doubles_cpr(self):
        """At 200 PSA, all CPRs should be exactly 2× the 100 PSA CPRs."""
        smms_100 = self.model.psa_model(n_months=36, psa_speed=100.0)
        smms_200 = self.model.psa_model(n_months=36, psa_speed=200.0)

        cpr_100 = np.array([self.model.smm_to_cpr(s) for s in smms_100])
        cpr_200 = np.array([self.model.smm_to_cpr(s) for s in smms_200])

        # Allow small floating point tolerance
        ratio = cpr_200 / np.where(cpr_100 > 1e-10, cpr_100, 1e-10)
        assert np.allclose(ratio, 2.0, atol=1e-6), (
            f"200 PSA CPRs should be exactly 2× 100 PSA CPRs. "
            f"Max deviation: {np.abs(ratio - 2.0).max():.10f}"
        )

    def test_psa_ramps_before_month30(self):
        """Before month 30, PSA CPRs should be strictly increasing."""
        smms = self.model.psa_model(n_months=36, psa_speed=100.0)
        cprs = np.array([self.model.smm_to_cpr(s) for s in smms[:30]])
        for i in range(1, len(cprs)):
            assert cprs[i] >= cprs[i - 1] - 1e-10, (
                f"CPR should be non-decreasing before month 30. "
                f"Month {i+1}: {cprs[i]:.6f} < Month {i}: {cprs[i-1]:.6f}"
            )

    def test_psa_flat_after_month30(self):
        """After month 30, PSA CPRs should be constant at the plateau."""
        smms = self.model.psa_model(n_months=60, psa_speed=150.0)
        cprs_after_30 = np.array([self.model.smm_to_cpr(s) for s in smms[30:]])
        assert np.allclose(cprs_after_30, cprs_after_30[0], atol=1e-8), (
            "CPRs should be constant after month 30"
        )

    def test_psa_500_five_times_100(self):
        """At 500 PSA, all CPRs should be 5× the 100 PSA CPRs."""
        smms_100 = self.model.psa_model(n_months=40, psa_speed=100.0)
        smms_500 = self.model.psa_model(n_months=40, psa_speed=500.0)
        cpr_100 = np.array([self.model.smm_to_cpr(s) for s in smms_100])
        cpr_500 = np.array([self.model.smm_to_cpr(s) for s in smms_500])
        ratio = cpr_500 / np.where(cpr_100 > 1e-10, cpr_100, 1e-10)
        assert np.allclose(ratio, 5.0, atol=1e-5)


class TestCPRSMMRoundtrip:

    def setup_method(self):
        self.model = PrepaymentModel()

    def test_cpr_smm_roundtrip(self):
        """cpr_to_smm(smm_to_cpr(0.015)) ≈ 0.015 (within 1e-8)."""
        original_smm = 0.015
        cpr = self.model.smm_to_cpr(original_smm)
        recovered_smm = self.model.cpr_to_smm(cpr)
        assert abs(recovered_smm - original_smm) < 1e-8, (
            f"SMM roundtrip failed: original={original_smm}, "
            f"after cpr={cpr:.8f}, recovered={recovered_smm:.10f}"
        )

    def test_smm_cpr_roundtrip(self):
        """smm_to_cpr(cpr_to_smm(0.12)) ≈ 0.12 (within 1e-8)."""
        original_cpr = 0.12
        smm = self.model.cpr_to_smm(original_cpr)
        recovered_cpr = self.model.smm_to_cpr(smm)
        assert abs(recovered_cpr - original_cpr) < 1e-8

    def test_cpr_smm_monotone(self):
        """Higher CPR should produce higher SMM."""
        cprs = [0.0, 0.05, 0.10, 0.15, 0.20, 0.30]
        smms = [self.model.cpr_to_smm(c) for c in cprs]
        for i in range(1, len(smms)):
            assert smms[i] >= smms[i - 1], "CPR → SMM conversion should be monotone increasing"

    def test_zero_cpr_zero_smm(self):
        """CPR=0 should give SMM=0."""
        assert self.model.cpr_to_smm(0.0) == 0.0

    def test_cpr_model_constant(self):
        """CPR model should return uniform array."""
        smms = self.model.cpr_model(n_months=12, base_cpr=0.10)
        assert len(smms) == 12
        assert np.allclose(smms, smms[0]), "CPR model should be constant across months"


class TestDynamicCPR:

    def setup_method(self):
        self.model = PrepaymentModel()

    def test_dynamic_cpr_returns_correct_length(self):
        """Dynamic CPR model should return array of length n_months."""
        n = 24
        sofr = np.full(n, 0.04)
        unemp = np.full(n, 0.04)
        smms = self.model.dynamic_cpr_model(n, 0.15, sofr, unemp)
        assert len(smms) == n

    def test_dynamic_cpr_outputs_valid_smm(self):
        """All SMM values should be in (0, 1)."""
        n = 24
        sofr = np.linspace(0.03, 0.06, n)
        unemp = np.full(n, 0.045)
        smms = self.model.dynamic_cpr_model(n, 0.15, sofr, unemp)
        assert np.all(smms > 0) and np.all(smms < 1), (
            f"SMM values out of range: min={smms.min():.4f}, max={smms.max():.4f}"
        )

    def test_rate_increase_slows_prepayment(self):
        """Rising rates should reduce prepayment speeds (negative Δrate coefficient)."""
        n = 12
        unemp = np.full(n, 0.04)
        smms_low = self.model.dynamic_cpr_model(n, 0.15, np.full(n, 0.03), unemp)
        smms_high = self.model.dynamic_cpr_model(n, 0.15, np.full(n, 0.08), unemp)
        # Higher rates → lower prepayments on average
        assert smms_high.mean() < smms_low.mean(), (
            "Higher SOFR should reduce prepayment speeds"
        )
