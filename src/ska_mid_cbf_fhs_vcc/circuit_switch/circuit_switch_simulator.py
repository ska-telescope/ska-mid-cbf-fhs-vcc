from __future__ import annotations

from ska_mid_cbf_fhs_common import SimulatorApi

__all__ = ["CircuitSwitchSimulator"]


class CircuitSwitchSimulator(SimulatorApi):
    def status(self, clear: bool = False) -> dict:
        return {
            "num_inputs": 10,
            "num_outputs": 10,
            "connected": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
        }
