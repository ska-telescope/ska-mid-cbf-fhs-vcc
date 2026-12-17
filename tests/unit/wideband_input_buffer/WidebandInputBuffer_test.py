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
        if manager.health_manager.is_polling():
            manager.health_manager.stop_polling()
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

    def test_register_polling_healthstate_ok(self, wideband_input_buffer: WidebandInputBufferManager):
        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()

        wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
        wideband_input_buffer.expected_dish_id = "MKT001"
        wideband_input_buffer.start().await_result()

        time.sleep(1.5)  # wait for polling to run at least once

        health_state = wideband_input_buffer.get_health_state()

        wideband_input_buffer.stop().await_result()

        assert health_state is HealthState.OK

    def test_register_polling_healthstate_failed(self, wideband_input_buffer: WidebandInputBufferManager):
        with open("tests/test_data/ip_block_config/wideband_input_buffer_health_failure.json", "r") as f:
            config_json = f.read()

        wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
        wideband_input_buffer.expected_dish_id = "MKT001"
        wideband_input_buffer.start().await_result()

        time.sleep(1.5)  # wait for polling to run at least once

        health_state = wideband_input_buffer.get_health_state()

        wideband_input_buffer.stop().await_result()

        assert health_state is HealthState.FAILED

    def test_ber_healthy(self, wideband_input_buffer: WidebandInputBufferManager):
        ok_status = {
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

        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()

        with mock.patch("ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferSimulator.status", return_value=ok_status):
            wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
            wideband_input_buffer.expected_dish_id = "MKT001"
            wideband_input_buffer.start().await_result()

            time.sleep(1.5)  # wait for polling to run at least once

            health_state = wideband_input_buffer.get_health_state()

            wideband_input_buffer.stop().await_result()

            assert wideband_input_buffer.bit_error_rate < BER_DEGRADED_THRESHOLD
            assert health_state is HealthState.OK

    def test_ber_healthy_band5(self, wideband_input_buffer: WidebandInputBufferManager):
        ok_status = {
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

            time.sleep(1.5)  # wait for polling to run at least once

            health_state = wideband_input_buffer.get_health_state()

            wideband_input_buffer.stop().await_result()

            assert wideband_input_buffer.bit_error_rate < BER_DEGRADED_THRESHOLD
            assert health_state is HealthState.OK

    def test_ber_degraded(self, wideband_input_buffer: WidebandInputBufferManager):
        bad_status = {
            "receive_enable": True,
            "state_run": True,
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

            time.sleep(1.5)  # wait for polling to run at least once

            health_state = wideband_input_buffer.get_health_state()

            wideband_input_buffer.stop().await_result()

            assert wideband_input_buffer.bit_error_rate >= BER_DEGRADED_THRESHOLD
            assert wideband_input_buffer.bit_error_rate < BER_FAILED_THRESHOLD
            assert health_state is HealthState.DEGRADED

    def test_ber_failed(self, wideband_input_buffer: WidebandInputBufferManager):
        bad_status = {
            "receive_enable": True,
            "state_run": True,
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

            time.sleep(1.5)  # wait for polling to run at least once

            health_state = wideband_input_buffer.get_health_state()

            wideband_input_buffer.stop().await_result()

            assert wideband_input_buffer.bit_error_rate >= BER_FAILED_THRESHOLD
            assert health_state is HealthState.FAILED

    def test_determine_ber_component_status_invalid_band(self, wideband_input_buffer: WidebandInputBufferManager):
        bad_status = WidebandInputBufferStatus.from_dict(
            {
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
                "meta_band_id": 9,
                "meta_utc_time_code": 0,
                "meta_transport_sample_rate": 3960000000,
                "meta_hardware_source_id": 0,
                "rx_packet_rate": 1500000,
                "rx_sample_rate": 3960000000,
            }
        )

        with pytest.raises(RuntimeError):
            wideband_input_buffer.determine_ber_component_status(bad_status)

    def test_wib_state_healthstate_ok(self, wideband_input_buffer: WidebandInputBufferManager):
        stage = 0

        def status_gen():
            while True:
                if stage == 0:
                    yield {
                        "receive_enable": True,
                        "state_run": False,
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
                else:
                    yield {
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

        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()

        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferSimulator.status",
            side_effect=status_gen(),
            create=True,
        ):
            wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
            wideband_input_buffer.expected_dish_id = "MKT001"
            wideband_input_buffer.start().await_result()

            time.sleep(1.5)  # wait for polling to run at least once

            health_state = wideband_input_buffer.get_health_state()
            assert health_state is HealthState.OK

            stage = 1
            time.sleep(1.5)

            health_state = wideband_input_buffer.get_health_state()
            assert health_state is HealthState.OK

            wideband_input_buffer.stop().await_result()

    def test_wib_state_healthstate_failure_and_recovery(self, wideband_input_buffer: WidebandInputBufferManager):
        stage = 0

        def status_gen():
            while True:
                if stage == 0:
                    yield {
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
                elif stage == 1:
                    yield {
                        "receive_enable": True,
                        "state_run": False,
                        "packet_error": False,
                        "packet_drop": False,
                        "link_failure": False,
                        "buffer_overflow": True,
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
                elif stage == 2:
                    yield {
                        "receive_enable": True,
                        "state_run": True,
                        "packet_error": False,
                        "packet_drop": False,
                        "link_failure": False,
                        "buffer_overflow": True,  # trigger warning log + still HealthState.FAILED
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
                else:
                    yield {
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

        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()

        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferSimulator.status",
                side_effect=status_gen(),
                create=True,
            ),
            mock.patch(
                "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferSimulator.clear_faults",
            ) as mock_sim_clear_faults,
        ):
            wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
            wideband_input_buffer.expected_dish_id = "MKT001"
            wideband_input_buffer.start().await_result()

            time.sleep(1.5)  # wait for polling to run at least once

            health_state = wideband_input_buffer.get_health_state()
            assert health_state is HealthState.OK

            stage = 1
            time.sleep(1.5)

            health_state = wideband_input_buffer.get_health_state()
            assert health_state is HealthState.FAILED

            mock_sim_clear_faults.reset_mock()

            stage = 2
            time.sleep(4)

            health_state = wideband_input_buffer.get_health_state()
            assert health_state is HealthState.FAILED
            mock_sim_clear_faults.assert_called_once()

            stage = 3
            time.sleep(1.5)

            health_state = wideband_input_buffer.get_health_state()
            assert health_state is HealthState.OK

            wideband_input_buffer.stop().await_result()

    def test_wib_state_only_recovers_after_multiple_polls(self, wideband_input_buffer: WidebandInputBufferManager):
        init_status = WidebandInputBufferStatus(
            receive_enable=True,
            state_run=True,
            packet_error=False,
            packet_drop=False,
            link_failure=False,
            buffer_overflow=False,
            error=False,
            firmware_band=1,
            stream_rate=1500000,
            packet_rate=1500000,
            noise_diode_transition_holdoff_count=1,
            packet_error_count=0,
            packet_drop_count=0,
            loss_of_signal_seconds=0,
            meta_ethertype=1,
            meta_dish_id=1,
            meta_band_id=1,
            meta_utc_time_code=0,
            meta_transport_sample_rate=3960000000,
            meta_hardware_source_id=0,
            rx_packet_rate=1500000,
            rx_sample_rate=3960000000,
        )
        bad_status = WidebandInputBufferStatus(
            receive_enable=True,
            state_run=False,
            packet_error=False,
            packet_drop=False,
            link_failure=True,
            buffer_overflow=False,
            error=False,
            firmware_band=1,
            stream_rate=1500000,
            packet_rate=1500000,
            noise_diode_transition_holdoff_count=1,
            packet_error_count=0,
            packet_drop_count=0,
            loss_of_signal_seconds=0,
            meta_ethertype=1,
            meta_dish_id=1,
            meta_band_id=1,
            meta_utc_time_code=0,
            meta_transport_sample_rate=3960000000,
            meta_hardware_source_id=0,
            rx_packet_rate=1500000,
            rx_sample_rate=3960000000,
        )
        recovered_status = WidebandInputBufferStatus(
            receive_enable=True,
            state_run=True,
            packet_error=False,
            packet_drop=False,
            link_failure=False,
            buffer_overflow=False,
            error=False,
            firmware_band=1,
            stream_rate=1500000,
            packet_rate=1500000,
            noise_diode_transition_holdoff_count=1,
            packet_error_count=0,
            packet_drop_count=0,
            loss_of_signal_seconds=0,
            meta_ethertype=1,
            meta_dish_id=1,
            meta_band_id=1,
            meta_utc_time_code=0,
            meta_transport_sample_rate=3960000000,
            meta_hardware_source_id=0,
            rx_packet_rate=1500000,
            rx_sample_rate=3960000000,
        )

        with open("tests/test_data/ip_block_config/wideband_input_buffer.json", "r") as f:
            config_json = f.read()

        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferSimulator.clear_faults",
            ) as mock_sim_clear_faults,
            mock.patch(
                "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferSimulator.clear_fault_counters",
            ) as mock_sim_clear_fault_counters,
        ):
            wideband_input_buffer.configure(WidebandInputBufferConfig.from_validated_json(config_json))
            wideband_input_buffer.expected_dish_id = "MKT001"

            wideband_input_buffer.determine_component_statuses_from_ip_block_status(init_status)
            wideband_input_buffer.determine_component_statuses_from_ip_block_status(bad_status)
            mock_sim_clear_fault_counters.reset_mock()

            for _ in range(30):  # trigger info log
                wideband_input_buffer.determine_component_statuses_from_ip_block_status(bad_status)
            mock_sim_clear_fault_counters.assert_called_once()  # clearfaultcounters called regardless of wib state

            mock_sim_clear_faults.reset_mock()
            mock_sim_clear_fault_counters.reset_mock()

            wideband_input_buffer.determine_component_statuses_from_ip_block_status(recovered_status)
            mock_sim_clear_faults.assert_not_called()

            wideband_input_buffer.determine_component_statuses_from_ip_block_status(recovered_status)
            mock_sim_clear_faults.assert_not_called()

            wideband_input_buffer.determine_component_statuses_from_ip_block_status(recovered_status)
            mock_sim_clear_faults.assert_called_once()

            for _ in range(27):
                wideband_input_buffer.determine_component_statuses_from_ip_block_status(recovered_status)
            mock_sim_clear_fault_counters.assert_called_once()  # clearfaultcounters called regardless of wib state
