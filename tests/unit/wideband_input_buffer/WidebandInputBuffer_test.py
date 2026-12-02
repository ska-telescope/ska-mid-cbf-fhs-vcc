import time
from unittest import mock

import pytest
from ska_control_model import HealthState, SimulationMode

from ska_mid_cbf_fhs_vcc.grpc.vcc_driver_grpc_client import VccDriverGRPCClient
from ska_mid_cbf_fhs_vcc.wideband_input_buffer.constants import (
    BER_DEGRADED_THRESHOLD,
    BER_FAILED_THRESHOLD,
)
from ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager import (
    WidebandInputBufferConfig,
    WidebandInputBufferManager,
    WidebandInputBufferStatus,
)


class TestWidebandInputBuffer:
    @pytest.fixture(scope="function")
    def wideband_input_buffer(self):
        """Fixture to set up the Wideband Input Buffer."""
        manager = WidebandInputBufferManager(
            ip_block_id="WidebandInputBuffer",
            controlling_device_name="n/a",
            bitstream_path="n/a",
            bitstream_id="n/a",
            bitstream_version="n/a",
            firmware_ip_block_id="n/a",
            health_monitor_poll_interval=1,
            update_health_state_callback=lambda *_: None,
            create_log_file=False,
            firmware_api_class=VccDriverGRPCClient,
            grpc_host="0.0.0.0",
            grpc_port="50051",
        )
        yield manager
        if manager.health_monitor.is_polling():
            manager.health_monitor.stop_polling()
        del manager

    def test_configure(self, wideband_input_buffer: WidebandInputBufferManager):
        """Test the configure method of the Wideband Input Buffer."""
        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()
        result = wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
        assert result == 0, f"Expected return code 0, got {result}"

    def test_deconfigure(self, wideband_input_buffer: WidebandInputBufferManager):
        """Test the deconfigure method of the Wideband Input Buffer."""
        self.test_configure(wideband_input_buffer)
        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()
        result = wideband_input_buffer.deconfigure(WidebandInputBufferConfig.from_validated_json(config_json))
        assert result == 0, f"Expected return code 0, got {result}"

    def test_status(self, wideband_input_buffer: WidebandInputBufferManager):
        """Test the status method of the Wideband Input Buffer."""
        wideband_input_buffer.status(clear=False)  # implicitly assert no errors raised

    def test_recover(self, wideband_input_buffer: WidebandInputBufferManager):
        """Test the recover method of the Wideband Input Buffer."""
        result = wideband_input_buffer.recover()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_start(self, wideband_input_buffer: WidebandInputBufferManager):
        """Test the start method of the Wideband Input Buffer."""
        result = wideband_input_buffer.start().await_result()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_stop(self, wideband_input_buffer: WidebandInputBufferManager):
        """Test the stop method of the Wideband Input Buffer."""
        result = wideband_input_buffer.stop().await_result()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_stop_failed(self, wideband_input_buffer: WidebandInputBufferManager):
        """Test the stop method of the Wideband Input Buffer."""
        with mock.patch("ska_mid_cbf_fhs_common.BaseMonitoringIPBlockManager.stop", return_value=1):
            result = wideband_input_buffer.stop().await_result()
            assert result == 1, f"Expected return code 1, got {result}"

    @pytest.mark.xdist_group("long2")
    def test_stop_failed_emulation_mode(self):
        """Test the stop method of the Wideband Input Buffer."""
        with (
            mock.patch("ska_mid_cbf_fhs_common.EmulatorApi", autospec=True) as mock_emu_api,
            mock.patch("ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferManager.emulator_api_class", mock_emu_api),
            mock.patch("ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.STOP_TIMEOUT_SEC", new=3.0),
            mock.patch("ska_mid_cbf_fhs_common.BaseMonitoringIPBlockManager.stop", return_value=0),
        ):
            mock_emu_api.state = lambda: "BADSTATE"
            manager = WidebandInputBufferManager(
                ip_block_id="WidebandInputBuffer",
                controlling_device_name="n/a",
                bitstream_path="n/a",
                bitstream_id="n/a",
                bitstream_version="n/a",
                firmware_ip_block_id="n/a",
                health_monitor_poll_interval=1,
                update_health_state_callback=lambda *_: None,
                create_log_file=False,
                firmware_api_class=VccDriverGRPCClient,
                grpc_host="0.0.0.0",
                grpc_port="50051",
                simulation_mode=SimulationMode.FALSE,
                emulation_mode=True,
                emulator_id="null",
                emulator_ip_block_id="null",
                emulator_status_cache_url="null",
            )
            result = manager.stop().await_result()
            assert result == 1, f"Expected return code 1, got {result}"

    @pytest.mark.xdist_group("long3")
    def test_register_polling_healthstate_ok(self, wideband_input_buffer: WidebandInputBufferManager):
        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()

        wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
        wideband_input_buffer.expected_dish_id = "MKT001"
        wideband_input_buffer.start().await_result()
        wideband_input_buffer.poll_counter = 29

        time.sleep(5)  # wait for polling to run at least once

        health_state = wideband_input_buffer.get_health_state()

        wideband_input_buffer.stop().await_result()

        assert health_state.value is HealthState.OK.value

    @pytest.mark.xdist_group("long1")
    def test_register_polling_healthstate_failed(self, wideband_input_buffer: WidebandInputBufferManager):
        with open("tests/test_data/ip_block_config/wideband_input_buffer_health_failure.json", "r") as f:
            config_json = f.read()

        wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
        wideband_input_buffer.expected_dish_id = "MKT001"
        wideband_input_buffer.start().await_result()
        wideband_input_buffer.poll_counter = 29

        time.sleep(2)  # wait for polling to run at least once

        health_state = wideband_input_buffer.get_health_state()

        wideband_input_buffer.stop().await_result()

        assert health_state.value is HealthState.FAILED.value

    @pytest.mark.xdist_group("long2")
    def test_ber_healthy(self, wideband_input_buffer: WidebandInputBufferManager):
        ok_status = {
            "receive_enable": True,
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

        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()

        with mock.patch("ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferSimulator.status", return_value=ok_status):
            wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
            wideband_input_buffer.expected_dish_id = "MKT001"
            wideband_input_buffer.start().await_result()
            wideband_input_buffer.poll_counter = 29

            time.sleep(2)  # wait for polling to run at least once

            health_state = wideband_input_buffer.get_health_state()

            wideband_input_buffer.stop().await_result()

            assert wideband_input_buffer.bit_error_rate < BER_DEGRADED_THRESHOLD
            assert health_state.value is HealthState.OK.value

    @pytest.mark.xdist_group("long3")
    def test_ber_healthy_band5(self, wideband_input_buffer: WidebandInputBufferManager):
        ok_status = {
            "receive_enable": True,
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
            "meta_band_id": 5,
            "meta_utc_time_code": 0,
            "meta_transport_sample_rate": 3960000000,
            "meta_hardware_source_id": 0,
            "rx_packet_rate": 1500000,
            "rx_sample_rate": 3960000000,
        }

        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()

        with mock.patch("ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferSimulator.status", return_value=ok_status):
            wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
            wideband_input_buffer.expected_dish_id = "MKT001"
            wideband_input_buffer.start().await_result()
            wideband_input_buffer.poll_counter = 29

            time.sleep(2)  # wait for polling to run at least once

            health_state = wideband_input_buffer.get_health_state()

            wideband_input_buffer.stop().await_result()

            assert wideband_input_buffer.bit_error_rate < BER_DEGRADED_THRESHOLD
            assert health_state.value is HealthState.OK.value

    @pytest.mark.xdist_group("long4")
    def test_ber_degraded(self, wideband_input_buffer: WidebandInputBufferManager):
        bad_status = {
            "receive_enable": True,
            "packet_error": True,
            "packet_drop": False,
            "link_failure": False,
            "buffer_overflow": False,
            "error": False,
            "firmware_band": 1,
            "stream_rate": 1500000,
            "packet_rate": 1500000,
            "noise_diode_transition_holdoff_count": 1,
            "packet_error_count": 1,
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

        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()

        with mock.patch("ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferSimulator.status", return_value=bad_status):
            wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
            wideband_input_buffer.expected_dish_id = "MKT001"
            wideband_input_buffer.start().await_result()
            wideband_input_buffer.poll_counter = 29

            time.sleep(2)  # wait for polling to run at least once

            health_state = wideband_input_buffer.get_health_state()

            wideband_input_buffer.stop().await_result()

            assert wideband_input_buffer.bit_error_rate >= BER_DEGRADED_THRESHOLD
            assert wideband_input_buffer.bit_error_rate < BER_FAILED_THRESHOLD
            assert health_state.value is HealthState.DEGRADED.value

    @pytest.mark.xdist_group("long4")
    def test_ber_failed(self, wideband_input_buffer: WidebandInputBufferManager):
        bad_status = {
            "receive_enable": True,
            "packet_error": True,
            "packet_drop": False,
            "link_failure": False,
            "buffer_overflow": False,
            "error": False,
            "firmware_band": 1,
            "stream_rate": 1500000,
            "packet_rate": 1500000,
            "noise_diode_transition_holdoff_count": 1,
            "packet_error_count": 2,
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

        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()

        with mock.patch("ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferSimulator.status", return_value=bad_status):
            wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
            wideband_input_buffer.expected_dish_id = "MKT001"
            wideband_input_buffer.start().await_result()
            wideband_input_buffer.poll_counter = 29

            time.sleep(2)  # wait for polling to run at least once

            health_state = wideband_input_buffer.get_health_state()

            wideband_input_buffer.stop().await_result()

            assert wideband_input_buffer.bit_error_rate >= BER_FAILED_THRESHOLD
            assert health_state.value is HealthState.FAILED.value

    def test_calculate_ber_healthstate_invalid_band(self, wideband_input_buffer: WidebandInputBufferManager):
        bad_status = WidebandInputBufferStatus.from_dict(
            {
                "receive_enable": True,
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
                "meta_band_id": 9,
                "meta_utc_time_code": 0,
                "meta_transport_sample_rate": 3960000000,
                "meta_hardware_source_id": 0,
                "rx_packet_rate": 1500000,
                "rx_sample_rate": 3960000000,
            }
        )

        with pytest.raises(RuntimeError):
            wideband_input_buffer.calculate_ber_healthstate(bad_status)
