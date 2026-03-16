"""
NEXUS-POOL LSTM: Forecasts 3-month-ahead pool inadimplência (90d default rate)
for a given FIDC pool, given the last 24 months of pool metrics.

Input shape:  (batch_size, seq_len=24, n_features=12)
Output shape: (batch_size, 3)  — forecasts for t+1, t+2, t+3
"""

from __future__ import annotations

from typing import Optional

try:
    import torch
    import torch.nn as nn
    _TORCH_AVAILABLE = True
except ImportError:
    _TORCH_AVAILABLE = False


if _TORCH_AVAILABLE:

    class PoolInadimplenciaLSTM(nn.Module):
        """
        LSTM + Multi-head Attention for FIDC pool default rate forecasting.

        Input features per timestep (n_features=12):
        0. inadimplencia_90d (target, lagged)
        1. inadimplencia_360d
        2. subordination_ratio
        3. pl_growth_mom
        4. new_receivables_volume (normalized)
        5. average_ticket_brl (log-scaled)
        6. selic_monthly
        7. cdi_monthly
        8. sector_default_rate_bcb
        9. unemployment_pnad
        10. usd_brl_ptax (for FX-sensitive pools)
        11. originator_financial_health_score (from PD model intermediate output)
        """

        N_FEATURES = 12
        OUTPUT_HORIZON = 3

        def __init__(
            self,
            input_size: int = 12,
            hidden_size: int = 128,
            num_layers: int = 2,
            dropout: float = 0.2,
            output_horizon: int = 3,
        ):
            super().__init__()
            self.input_size = input_size
            self.hidden_size = hidden_size
            self.num_layers = num_layers
            self.output_horizon = output_horizon

            self.lstm = nn.LSTM(
                input_size=input_size,
                hidden_size=hidden_size,
                num_layers=num_layers,
                dropout=dropout if num_layers > 1 else 0.0,
                batch_first=True,
            )
            self.attention = nn.MultiheadAttention(
                embed_dim=hidden_size,
                num_heads=4,
                batch_first=True,
                dropout=0.1,
            )
            self.layer_norm = nn.LayerNorm(hidden_size)
            self.fc = nn.Sequential(
                nn.Linear(hidden_size, 64),
                nn.ReLU(),
                nn.Dropout(0.1),
                nn.Linear(64, output_horizon),
                nn.Sigmoid(),   # Constrain output to [0, 1] — inadimplência is a rate
            )

        def forward(self, x: "torch.Tensor") -> "torch.Tensor":
            """
            x: (batch_size, seq_len, input_size)
            Returns: (batch_size, output_horizon) — forecasted inadimplência rates
            """
            lstm_out, _ = self.lstm(x)                         # (batch, seq, hidden)
            attn_out, _ = self.attention(lstm_out, lstm_out, lstm_out)
            out = self.layer_norm(lstm_out + attn_out)         # Residual connection
            out = out[:, -1, :]                                 # Take last timestep
            return self.fc(out)

        def predict_numpy(
            self, x: "torch.Tensor"
        ) -> "torch.Tensor":
            """Inference mode forward pass."""
            self.eval()
            with torch.no_grad():
                return self.forward(x)

else:
    # Stub class when PyTorch is not available
    class PoolInadimplenciaLSTM:  # type: ignore
        N_FEATURES = 12
        OUTPUT_HORIZON = 3

        def __init__(self, *args, **kwargs):
            raise ImportError("PyTorch is required for PoolInadimplenciaLSTM: pip install torch")

        def forward(self, x):
            raise ImportError("PyTorch is required")
