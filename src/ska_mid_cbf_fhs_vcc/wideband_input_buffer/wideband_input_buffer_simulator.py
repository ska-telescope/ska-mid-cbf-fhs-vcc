from __future__ import annotations

from ska_mid_cbf_fhs_common import BaseSimulatorApi

__all__ = ["WidebandInputBufferSimulator"]


# link_failure: bool
# buffer_overflow: bool
# loss_of_signal: int
# error: bool
# loss_of_signal_seconds: int
# meta_band_id: int
# meta_dish_id: int
# rx_sample_rate: int
# meta_transport_sample_rate: int


class WidebandInputBufferSimulator(BaseSimulatorApi):
    def status(self, clear: bool = False) -> dict:
        return {
            "link_failure": False,
            "buffer_overflow": False,
            "loss_of_signal": 0,
            "error": False,
            "loss_of_signal_seconds": 0,
            "meta_band_id": 1,
            "meta_dish_id": 1,
            "rx_sample_rate": 3960000000,
            "meta_transport_sample_rate": 3960000000,
            "packet_error": False,
            "packet_error_count": 0,
            "packet_drop": False,
            "packet_drop_count": 0,
            "rx_packet_rate": 1500000,
            "expected_sample_rate": 3960000000,
        }
