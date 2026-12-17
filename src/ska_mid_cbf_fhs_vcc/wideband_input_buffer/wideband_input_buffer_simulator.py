from __future__ import annotations

from ska_mid_cbf_fhs_common import ClearFaultsSimulatorApi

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


class WidebandInputBufferSimulator(ClearFaultsSimulatorApi):
    def status(self, clear: bool = False) -> dict:
        return {
            "receive_enable": True,
            "state_run": True,
            "packet_error": False,
            "packet_drop": False,
            "link_failure": False,
            "buffer_overflow": False,
            "error": False,
            "firmware_band": 1,
            "stream_rate": 1500000,
            "packet_rate": 1500000,
            "noise_diode_transition_holdoff_count": 1,
            "packet_error_count": 0,
            "packet_drop_count": 0,
            "loss_of_signal_seconds": 0,
            "meta_ethertype": 1,
            "meta_dish_id": 1,
            "meta_band_id": 1,
            "meta_utc_time_code": 0,
            "meta_transport_sample_rate": 3960000000,
            "meta_hardware_source_id": 0,
            "rx_packet_rate": 1500000,
            "rx_sample_rate": 3960000000,
        }
