# type: ignore[reportAttributeAccessIssue]
import datetime
import itertools
import json
import logging
import os
import time
from base64 import b64encode
from collections.abc import Generator, Iterable
from math import isnan, nan
from typing import Any, Literal
from unittest import mock

import pytest
import tango
from assertpy import assert_that
from ska_control_model import HealthState, ResultCode, SimulationMode, TaskStatus
from ska_control_model.future import AdminMode
from ska_mid_cbf_fhs_common import (
    LONG_RUNNING_COMMAND_RESULT_BUFFER_DEFAULT_MAX_SIZE,
    ConfigurableThreadedTestTangoContextManager,
    DeviceTestUtils,
    FhsState,
    FloatLike,
    FtileEthernetCastStats,
    FtileEthernetMacStats,
    FtileEthernetStatus,
    NonBlockingFunction,
    WidebandPowerMeterSimulator,
    WidebandPowerMeterStatus,
    gain_linear_to_db,
    power_linear_to_db,
)
from ska_tango_testing.harness import TangoTestHarnessContext
from ska_tango_testing.integration import TangoEventTracer
from tango import DevState

from ska_mid_cbf_fhs_vcc.helpers.frequency_band_enums import VCCBandGroup
from ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager import VCCAllBandsComponentManager
from ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_device import VCCAllBandsController
from ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_manager import VCCBitePacketErrorInjectorStimulus

EVENT_TIMEOUT = 30

TEST_MAPPING_PATH = "tests/test_data"

DEVICE_NAME = "test/vccallbands/1"

PWR_0_3_DB = power_linear_to_db(0.3)
PWR_0_4_DB = power_linear_to_db(0.4)
PWR_0_5_DB = power_linear_to_db(0.5)
PWR_0_6_DB = power_linear_to_db(0.6)
PWR_0_7_DB = power_linear_to_db(0.7)
PWR_0_8_DB = power_linear_to_db(0.8)
PWR_0_9_DB = power_linear_to_db(0.9)

GAIN_0_7_DB = gain_linear_to_db(0.7)

PWR_0_3_BO_0_7_DB = PWR_0_3_DB - GAIN_0_7_DB
PWR_0_4_BO_0_7_DB = PWR_0_4_DB - GAIN_0_7_DB
PWR_0_5_BO_0_7_DB = PWR_0_5_DB - GAIN_0_7_DB
PWR_0_6_BO_0_7_DB = PWR_0_6_DB - GAIN_0_7_DB
PWR_0_7_BO_0_7_DB = PWR_0_7_DB - GAIN_0_7_DB
PWR_0_8_BO_0_7_DB = PWR_0_8_DB - GAIN_0_7_DB
PWR_0_9_BO_0_7_DB = PWR_0_9_DB - GAIN_0_7_DB


@pytest.fixture(scope="session")  # Use "session" scope for true constants
def event_timeout() -> int:
    """Event tracer timeout."""
    return 10


@pytest.fixture(name="vcc_all_bands_device")
def vcc_all_bands_device_fixture(test_context: TangoTestHarnessContext) -> tango.DeviceProxy:
    """Fixture that returns the device under test.

    Args:
        test_context (:obj:`TangoTestHarnessContext`): The context in which the tests run.

    Returns:
        :obj:`tango.DeviceProxy`: A proxy to the device under test.
    """
    return test_context.get_device(DEVICE_NAME)


@pytest.fixture(name="vcc_all_bands_event_tracer", autouse=True)
def vcc_all_bands_tango_event_tracer(vcc_all_bands_device: tango.DeviceProxy) -> Generator[TangoEventTracer]:
    """Fixture that returns a TangoEventTracer for pertinent devices.
    Takes as parameter all required device proxy fixtures for this test module.

    Args:
        device_under_test (:obj:`tango.DeviceProxy`): Proxy to the device under test.

    Returns:
        :obj:`TangoEventTracer`: An event tracer for the device under test.
    """
    tracer = TangoEventTracer(
        event_enum_mapping={
            "adminMode": AdminMode,
            "healthState": HealthState,
        }
    )

    change_event_attr_list = [
        "longRunningCommandResult",
        "adminMode",
        "state",
        "healthState",
        "subarrayID",
    ]
    for attr in change_event_attr_list:
        tracer.subscribe_event(vcc_all_bands_device, attr)

    yield tracer

    tracer.unsubscribe_all()
    tracer.clear_events()


@pytest.fixture(scope="function")
def mock_component_manager(logger: logging.Logger):
    with (
        mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._init_ip_block_maps"),
        mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._init_ip_block_managers"),
        mock.patch("json.loads"),
    ):
        mock_device = mock.MagicMock(spec=VCCAllBandsController)
        mock_device.ip_blocks = b64encode(b"{}")
        mock_device.device_id = 1
        yield VCCAllBandsComponentManager(
            device=mock_device,
            logger=logger,
            simulation_mode=SimulationMode.TRUE,
            emulation_mode=False,
            create_log_file=False,
        )


@pytest.mark.forked
class TestVCCAllBandsController:
    @pytest.fixture(name="test_context", scope="module")
    def init_test_context(self):
        """
        Fixture to set up the VCC All Bands device for testing with a mock Tango database.
        """
        harness = ConfigurableThreadedTestTangoContextManager(timeout=30.0)
        os.environ["VCC_PRODUCT_PATH"] = TEST_MAPPING_PATH

        default_ip_block = {
            "emulator_ip_block_id": "n/a",
            "firmware_ip_block_id": "n/a",
        }
        ip_blocks = {
            "Ethernet200Gb": default_ip_block
            | {
                "ethernet_mode": "200GbE",
                "health_monitor_poll_interval": "1",
            },
            "B123VccOsppfbChannelizer": default_ip_block,
            "FrequencySliceSelection": default_ip_block,
            "PacketValidation": default_ip_block,
            "WidebandFrequencyShifter": default_ip_block,
            "WidebandInputBuffer": default_ip_block
            | {
                "health_monitor_poll_interval": "1",
            },
            "VCCStreamMerge1": default_ip_block,
            "VCCStreamMerge2": default_ip_block,
            "B123WidebandPowerMeter": default_ip_block,
            "B45AWidebandPowerMeter": default_ip_block,
            "B5BWidebandPowerMeter": default_ip_block,
            **{f"FS{i}WidebandPowerMeter": default_ip_block for i in range(1, 27)},
        }

        harness.add_device(
            device_name=DEVICE_NAME,
            device_class=VCCAllBandsController,
            device_id="1",
            device_version_num="1.0",
            device_gitlab_hash="n/a",
            emulator_port="5001",
            bitstream_path="tests/resources",
            bitstream_id="agilex-vcc",
            bitstream_version="0.0.1",
            simulation_mode="1",
            emulation_mode="0",
            logging_level="DEBUG",
            ip_blocks=b64encode(json.dumps(ip_blocks).encode("utf-8")).decode("ascii"),
            long_running_command_result_buffer_max_size=LONG_RUNNING_COMMAND_RESULT_BUFFER_DEFAULT_MAX_SIZE,
        )

        with harness as test_context:
            yield test_context

    def run_configure_scan(self, vcc_all_bands_device: tango.DeviceProxy, config_file_path: str = "tests/test_data/command_inputs/configure_scan.json"):
        with open(config_file_path) as config_file:
            config_str = config_file.read()
        vcc_all_bands_device.command_inout("ConfigureScan", config_str)

    def run_go_to_idle(self, vcc_all_bands_device: tango.DeviceProxy, config_file_path: str = "tests/test_data/command_inputs/go_to_idle.json"):
        with open(config_file_path) as config_file:
            config_str = config_file.read()
        vcc_all_bands_device.command_inout("GoToIdle", config_str)

    def run_configure_vcc_bite(self, vcc_all_bands_device: tango.DeviceProxy, config_file_path: str = "tests/test_data/command_inputs/configure_vcc_bite.json"):
        with open(config_file_path) as config_file:
            config_str = config_file.read()
        vcc_all_bands_device.command_inout("ConfigureVCCBite", config_str)

    def run_deconfigure_vcc_bite(
        self, vcc_all_bands_device: tango.DeviceProxy, config_file_path: str = "tests/test_data/command_inputs/deconfigure_vcc_bite.json"
    ):
        with open(config_file_path) as config_file:
            config_str = config_file.read()
        vcc_all_bands_device.command_inout("DeconfigureVCCBite", config_str)

    def run_configure_scan_assert_configured_state(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_configure_scan(vcc_all_bands_device)
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "ConfigureScan",
            passing_result_codes=[ResultCode.OK],
        )
        assert vcc_all_bands_device.read_attribute("configurationState").value == FhsState.CONFIGURED

    def test_init(self, vcc_all_bands_device: tango.DeviceProxy):
        assert vcc_all_bands_device.state() == DevState.ON

    def test_init_fw_mode_ok(self, logger: logging.Logger):
        with (
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_manager.VccDriverGRPCClient"),
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VccControllerGRPCClient") as mock_ctrl_grpc_client,
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._init_ip_block_maps"),
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._init_ip_block_managers"),
            mock.patch("json.loads"),
        ):
            mock_device = mock.MagicMock(spec=VCCAllBandsController)
            mock_device.ip_blocks = b64encode(b"{}")
            mock_device.device_id = 1
            _ = VCCAllBandsComponentManager(
                device=mock_device,
                logger=logger,
                simulation_mode=SimulationMode.FALSE,
                emulation_mode=False,
                create_log_file=False,
            )
            mock_ctrl_grpc_client.assert_called()

    def test_init_missing_vcc_product_path(self, logger: logging.Logger):
        with (
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._init_ip_block_maps"),
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._init_ip_block_managers"),
            mock.patch("json.loads"),
            mock.patch.dict(os.environ, {"VCC_PRODUCT_PATH": "tests/test_data/ip_block_status/"}),
            pytest.raises(RuntimeError),
        ):
            mock_device = mock.MagicMock(spec=VCCAllBandsController)
            mock_device.ip_blocks = b64encode(b"{}")
            mock_device.device_id = 1
            _ = VCCAllBandsComponentManager(
                device=mock_device,
                logger=logger,
                simulation_mode=SimulationMode.TRUE,
                emulation_mode=False,
                create_log_file=False,
            )

    def test_init_invalid_vlan_mapping_key(self, logger: logging.Logger):
        with (
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._init_ip_block_maps"),
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._init_ip_block_managers"),
            mock.patch("json.loads"),
            pytest.raises(KeyError),
        ):
            mock_device = mock.MagicMock(spec=VCCAllBandsController)
            mock_device.ip_blocks = b64encode(b"{}")
            mock_device.device_id = 99999999
            _ = VCCAllBandsComponentManager(
                device=mock_device,
                logger=logger,
                simulation_mode=SimulationMode.TRUE,
                emulation_mode=False,
                create_log_file=False,
            )

    def test_configuration_state_changes(self, mock_component_manager: VCCAllBandsComponentManager):
        assert mock_component_manager.configuration_state is FhsState.NOT_CONFIGURED
        mock_component_manager.set_configuration_state_if_transition_is_allowed(FhsState.CONFIGURING)
        assert mock_component_manager.configuration_state is FhsState.CONFIGURING
        mock_component_manager.set_configuration_state_if_transition_is_allowed(FhsState.CONFIGURED)
        assert mock_component_manager.configuration_state is FhsState.CONFIGURED
        mock_component_manager.set_configuration_state_if_transition_is_allowed(FhsState.FAULT)
        assert mock_component_manager.configuration_state is FhsState.FAULT
        with pytest.raises(RuntimeError):
            mock_component_manager.set_configuration_state_if_transition_is_allowed(FhsState.CONFIGURED)
        assert mock_component_manager.configuration_state is FhsState.FAULT

    def test_admin_mode_online(self, vcc_all_bands_device: tango.DeviceProxy):
        assert vcc_all_bands_device.adminMode == AdminMode.ONLINE

    def test_configure_scan(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_configure_scan_assert_configured_state(vcc_all_bands_device, vcc_all_bands_event_tracer)
        assert vcc_all_bands_device.read_attribute("bitErrorRate").value >= 0
        assert len(vcc_all_bands_device.read_attribute("vlanLookup").value) > 0
        assert len(vcc_all_bands_device.read_attribute("widebandLabels").value) == 3
        assert vcc_all_bands_device.read_attribute("freqWidth").value > 0
        assert len(vcc_all_bands_device.read_attribute("centerFreq").value) == 10
        assert json.loads(vcc_all_bands_device.read_attribute("hrMetadata").value[0]).get("fs_id", None) == 9
        assert datetime.datetime.fromisoformat(vcc_all_bands_device.read_attribute("hrTimestamp").value) <= datetime.datetime.now()

    def test_configure_scan_validation_failure(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_configure_scan(vcc_all_bands_device, "tests/test_data/command_inputs/configure_scan_invalid.json")
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "ConfigureScan",
            passing_result_codes=[ResultCode.REJECTED],
        )

    def test_configure_scan_unsupported_band(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_configure_scan(vcc_all_bands_device, "tests/test_data/command_inputs/configure_scan_unsupported_band.json")
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "ConfigureScan",
            passing_result_codes=[ResultCode.FAILED],
        )

    def test_configure_scan_wrong_num_gains(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_configure_scan(vcc_all_bands_device, "tests/test_data/command_inputs/configure_scan_wrong_num_gains.json")
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "ConfigureScan",
            passing_result_codes=[ResultCode.FAILED],
        )

    def test_configure_scan_unexpected_exception(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._stop_power_meter_polling",
            side_effect=Exception("mock_error"),
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.FAILED],
            )

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("ska_mid_cbf_fhs_vcc.b123_vcc_osppfb_channelizer.b123_vcc_osppfb_channelizer_manager.B123VccOsppfbChannelizerManager", [1]),
            ("ska_mid_cbf_fhs_vcc.wideband_frequency_shifter.wideband_frequency_shifter_manager.WidebandFrequencyShifterManager", [1]),
            ("ska_mid_cbf_fhs_vcc.frequency_slice_selection.frequency_slice_selection_manager.FrequencySliceSelectionManager", [1]),
            ("ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferManager", [1]),
            ("ska_mid_cbf_fhs_common.WidebandPowerMeterManager", [1]),
            ("ska_mid_cbf_fhs_common.WidebandPowerMeterManager", [0, 0, 0, 1]),
            ("ska_mid_cbf_fhs_vcc.vcc_stream_merge.vcc_stream_merge_manager.VCCStreamMergeManager", [1]),
        ],
    )
    def test_configure_scan_ip_block_configure_failed(
        self, patch_class: str, side_effect: Iterable[Any], vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer
    ):
        with mock.patch(
            f"{patch_class}.configure",
            side_effect=side_effect,
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.FAILED],
            )

    def test_configure_scan_wib_restart_failed(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferManager.stop",
                return_value=mock.MagicMock(NonBlockingFunction, await_result=lambda: 1),
            ),
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._sample_rate",
                new_callable=mock.PropertyMock,
                return_value=99999,
                create=True,
            ),
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.FAILED],
            )

    def test_configure_scan_invalid_vlan(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager.vlan_lookup",
            new_callable=mock.PropertyMock,
            return_value={f"b12_fs_{i:02}": 9999 for i in range(1, 11)},
            create=True,
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.FAILED],
            )

    def test_configure_scan_missing_vlan(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager.vlan_lookup",
            new_callable=mock.PropertyMock,
            return_value={f"b12_fs_{i:02}": 3100 + i for i in range(1, 7)},
            create=True,
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.FAILED],
            )

    def test_configure_scan_aborted(self, vcc_all_bands_device: tango.DeviceProxy):
        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsConfigureScanArgin.from_validated_json",
            ) as mock_load_argin,
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager.task_abort_event_is_set",
                return_value=True,
            ),
        ):
            self.run_configure_scan(vcc_all_bands_device)
            time.sleep(1)
            mock_load_argin.assert_not_called()

    def test_go_to_idle(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_configure_scan_assert_configured_state(vcc_all_bands_device, vcc_all_bands_event_tracer)
        self.run_go_to_idle(vcc_all_bands_device)
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "GoToIdle",
            passing_result_codes=[ResultCode.OK],
        )
        assert vcc_all_bands_device.read_attribute("configurationState").value == FhsState.NOT_CONFIGURED

    def test_go_to_idle_validation_failure(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_configure_scan_assert_configured_state(vcc_all_bands_device, vcc_all_bands_event_tracer)
        self.run_go_to_idle(vcc_all_bands_device, "tests/test_data/command_inputs/go_to_idle_invalid.json")
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "GoToIdle",
            passing_result_codes=[ResultCode.REJECTED],
        )

    def test_go_to_idle_unexpected_exception(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_configure_scan_assert_configured_state(vcc_all_bands_device, vcc_all_bands_event_tracer)
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._stop_power_meter_polling",
            side_effect=Exception("mock_error"),
        ):
            self.run_go_to_idle(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "GoToIdle",
                passing_result_codes=[ResultCode.FAILED],
            )

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("ska_mid_cbf_fhs_vcc.b123_vcc_osppfb_channelizer.b123_vcc_osppfb_channelizer_manager.B123VccOsppfbChannelizerManager", [1]),
            ("ska_mid_cbf_fhs_vcc.wideband_frequency_shifter.wideband_frequency_shifter_manager.WidebandFrequencyShifterManager", [1]),
            ("ska_mid_cbf_fhs_vcc.frequency_slice_selection.frequency_slice_selection_manager.FrequencySliceSelectionManager", [1]),
            ("ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_manager.WidebandInputBufferManager", [1]),
            ("ska_mid_cbf_fhs_common.WidebandPowerMeterManager", [1]),
            ("ska_mid_cbf_fhs_common.WidebandPowerMeterManager", [0, 0, 0, 1]),
            ("ska_mid_cbf_fhs_vcc.vcc_stream_merge.vcc_stream_merge_manager.VCCStreamMergeManager", [1]),
        ],
    )
    def test_go_to_idle_ip_block_deconfigure_failed(
        self, patch_class: str, side_effect: Iterable[Any], vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer
    ):
        self.run_configure_scan_assert_configured_state(vcc_all_bands_device, vcc_all_bands_event_tracer)
        with mock.patch(
            f"{patch_class}.deconfigure",
            side_effect=side_effect,
        ):
            self.run_go_to_idle(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "GoToIdle",
                passing_result_codes=[ResultCode.FAILED],
            )

    def test_go_to_idle_aborted(self, vcc_all_bands_device: tango.DeviceProxy):
        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsGoToIdleArgin.from_validated_json",
            ) as mock_load_argin,
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager.task_abort_event_is_set",
                return_value=True,
            ),
        ):
            self.run_go_to_idle(vcc_all_bands_device)
            time.sleep(1)
            mock_load_argin.assert_not_called()

    @pytest.mark.parametrize(
        ("current_subarray", "new_subarray", "expected_result"),
        [
            pytest.param(0, 0, ResultCode.OK, id="unassign_from_unassigned_vcc_ok"),
            pytest.param(0, 1, ResultCode.OK, id="assign_to_unassigned_vcc_ok"),
            pytest.param(1, 0, ResultCode.OK, id="unassign_from_assigned_vcc_ok"),
            pytest.param(1, 2, ResultCode.REJECTED, id="assign_to_assigned_vcc_rejected"),
            pytest.param(0, 33, ResultCode.REJECTED, id="id_out_of_range_rejected"),
        ],
    )
    def test_update_subarray_membership(
        self,
        current_subarray: int,
        new_subarray: int,
        expected_result: ResultCode,
        vcc_all_bands_device: tango.DeviceProxy,
        vcc_all_bands_event_tracer: TangoEventTracer,
    ):
        # Setup for unassign cases by first assigning subarray membership
        instant_fail = True
        if current_subarray != 0:
            vcc_all_bands_device.command_inout("UpdateSubarrayMembership", current_subarray)
            DeviceTestUtils.assert_lrc_completed(vcc_all_bands_device, vcc_all_bands_event_tracer, EVENT_TIMEOUT, "UpdateSubarrayMembership", [ResultCode.OK])
            instant_fail = False
            assert_that(vcc_all_bands_event_tracer).within_timeout(EVENT_TIMEOUT).has_change_event_occurred(
                device_name=vcc_all_bands_device,  # type: ignore[reportCallIssue]
                attribute_name="subarrayID",
                attribute_value=current_subarray,
                previous_value=0,
            )

        # Update subarray membership
        vcc_all_bands_device.command_inout("UpdateSubarrayMembership", new_subarray)
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "UpdateSubarrayMembership",
            [expected_result],
            instant_fail_on_non_passing_result=instant_fail,
        )
        if expected_result == ResultCode.OK:
            assert_that(vcc_all_bands_event_tracer).within_timeout(EVENT_TIMEOUT).has_change_event_occurred(
                device_name=vcc_all_bands_device,  # type: ignore[reportCallIssue]
                attribute_name="subarrayID",
                attribute_value=new_subarray,
                previous_value=current_subarray,
            )
        else:
            assert vcc_all_bands_device.subarrayID == current_subarray

    def test_update_subarray_membership_unexpected_error(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager.subarray_id",
            side_effect=Exception("mock_error"),
            new_callable=mock.PropertyMock,
            create=True,
        ):
            vcc_all_bands_device.command_inout("UpdateSubarrayMembership", 5)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "UpdateSubarrayMembership",
                [ResultCode.FAILED],
            )

    def test_configure_vcc_bite(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_configure_vcc_bite(vcc_all_bands_device)
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "ConfigureVCCBite",
            passing_result_codes=[ResultCode.OK],
        )

    def test_configure_vcc_bite_validation_failure(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_configure_vcc_bite(vcc_all_bands_device, "tests/test_data/command_inputs/configure_vcc_bite_invalid.json")
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "ConfigureVCCBite",
            passing_result_codes=[ResultCode.REJECTED],
        )

    def test_configure_vcc_bite_unexpected_exception(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_manager.VCCBiteManager.configure",
            side_effect=Exception("mock_error"),
        ):
            self.run_configure_vcc_bite(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureVCCBite",
                passing_result_codes=[ResultCode.FAILED],
            )

    def test_configure_vcc_bite_aborted(self, vcc_all_bands_device: tango.DeviceProxy):
        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsConfigureVCCBiteArgin.from_validated_json",
            ) as mock_load_argin,
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager.task_abort_event_is_set",
                return_value=True,
            ),
        ):
            self.run_configure_vcc_bite(vcc_all_bands_device)
            time.sleep(1)
            mock_load_argin.assert_not_called()

    def test_deconfigure_vcc_bite(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.test_configure_vcc_bite(vcc_all_bands_device, vcc_all_bands_event_tracer)
        self.run_deconfigure_vcc_bite(vcc_all_bands_device)
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "DeconfigureVCCBite",
            passing_result_codes=[ResultCode.OK],
        )

    def test_deconfigure_vcc_bite_validation_failure(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        self.run_deconfigure_vcc_bite(vcc_all_bands_device, "tests/test_data/command_inputs/deconfigure_vcc_bite_invalid.json")
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "DeconfigureVCCBite",
            passing_result_codes=[ResultCode.REJECTED],
        )

    def test_deconfigure_vcc_bite_unexpected_exception(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_manager.VCCBiteManager.deconfigure",
            side_effect=Exception("mock_error"),
        ):
            self.run_deconfigure_vcc_bite(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "DeconfigureVCCBite",
                passing_result_codes=[ResultCode.FAILED],
            )

    def test_deconfigure_vcc_bite_aborted(self, vcc_all_bands_device: tango.DeviceProxy):
        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsDeconfigureVCCBiteArgin.from_validated_json",
            ) as mock_load_argin,
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager.task_abort_event_is_set",
                return_value=True,
            ),
        ):
            self.run_deconfigure_vcc_bite(vcc_all_bands_device)
            time.sleep(1)
            mock_load_argin.assert_not_called()

    def test_abort(self, vcc_all_bands_device: tango.DeviceProxy):
        with (
            mock.patch(
                "ska_mid_cbf_fhs_common.FhsControllerComponentManagerBase.abort_tasks",
                return_value=(TaskStatus.IN_PROGRESS, "mock_msg"),
            ) as mock_abort_tasks,
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_device.ResultCode", return_value=mock.MagicMock(spec=ResultCode)) as mock_rc,
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_device.Event.wait", return_value=True),
        ):
            vcc_all_bands_device.command_inout("Abort", "")
            mock_abort_tasks.assert_called()
            assert len(mock_rc.OK.mock_calls) >= 1

    def test_abort_bad_status(self, vcc_all_bands_device: tango.DeviceProxy):
        with (
            mock.patch(
                "ska_mid_cbf_fhs_common.FhsControllerComponentManagerBase.abort_tasks",
                return_value=(TaskStatus.NOT_FOUND, "mock_msg"),
            ) as mock_abort_tasks,
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_device.ResultCode", return_value=mock.MagicMock(spec=ResultCode)) as mock_rc,
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_device.Event.wait", return_value=True),
        ):
            vcc_all_bands_device.command_inout("Abort", "")
            mock_abort_tasks.assert_called()
            assert len(mock_rc.FAILED.mock_calls) >= 1

    def test_abort_event_not_set(self, vcc_all_bands_device: tango.DeviceProxy):
        with (
            mock.patch(
                "ska_mid_cbf_fhs_common.FhsControllerComponentManagerBase.abort_tasks",
                return_value=(TaskStatus.IN_PROGRESS, "mock_msg"),
            ) as mock_abort_tasks,
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_device.ResultCode", return_value=mock.MagicMock(spec=ResultCode)) as mock_rc,
            mock.patch("ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_device.Event.wait", side_effect=lambda timeout=None: timeout != 3),
        ):
            vcc_all_bands_device.command_inout("Abort", "")
            mock_abort_tasks.assert_called()
            assert len(mock_rc.FAILED.mock_calls) >= 1

    def test_inject_packet_error_ok(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        stimulus_json = VCCBitePacketErrorInjectorStimulus(error_count=16, inject_flag_err=True).to_json()
        self.test_configure_vcc_bite(vcc_all_bands_device, vcc_all_bands_event_tracer)
        [result_code], _ = vcc_all_bands_device.command_inout("VCCBiteInjectPacketError", stimulus_json)
        assert result_code == ResultCode.OK

    def test_inject_packet_error_bad_input_rejected(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        stimulus_json = '{"error_count": -1}'
        self.test_configure_vcc_bite(vcc_all_bands_device, vcc_all_bands_event_tracer)
        [result_code], _ = vcc_all_bands_device.command_inout("VCCBiteInjectPacketError", stimulus_json)
        assert result_code == ResultCode.REJECTED

    def test_inject_packet_error_wrong_data_source_rejected(self, vcc_all_bands_device: tango.DeviceProxy):
        stimulus_json = VCCBitePacketErrorInjectorStimulus(error_count=16, inject_flag_err=True).to_json()
        [result_code], _ = vcc_all_bands_device.command_inout("VCCBiteInjectPacketError", stimulus_json)
        assert result_code == ResultCode.REJECTED

    def test_inject_packet_error_unexpected_exception(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        stimulus_json = VCCBitePacketErrorInjectorStimulus(error_count=16, inject_flag_err=True).to_json()
        self.test_configure_vcc_bite(vcc_all_bands_device, vcc_all_bands_event_tracer)
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_manager.VCCBiteManager.stimulate_packet_error_injector",
            side_effect=Exception("mock_error"),
        ):
            [result_code], _ = vcc_all_bands_device.command_inout("VCCBiteInjectPacketError", stimulus_json)
            assert result_code == ResultCode.FAILED

    def test_teardown(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._stop_power_meter_polling"
        ) as mock_stop_polling:
            self.run_configure_scan_assert_configured_state(vcc_all_bands_device, vcc_all_bands_event_tracer)
            mock_stop_polling.reset_mock()
            vcc_all_bands_device.command_inout("Init")
            time.sleep(1)
            mock_stop_polling.assert_called()

    def test_healthinfo_healthy(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        wib_status = {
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

        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create=True,
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.OK

            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info == ""

    def test_healthinfo_degraded(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        wib_status = {
            "link_failure": False,
            "buffer_overflow": False,
            "loss_of_signal": 0,
            "error": False,
            "loss_of_signal_seconds": 0,
            "meta_band_id": 1,
            "meta_dish_id": 1,
            "rx_sample_rate": 3960000000,
            "meta_transport_sample_rate": 3960000000,
            "packet_error": True,
            "packet_error_count": 1,
            "packet_drop": False,
            "packet_drop_count": 0,
            "rx_packet_rate": 1500000,
            "expected_sample_rate": 3960000000,
        }

        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create=True,
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.DEGRADED

            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info != ""

            health_info_dict = json.loads(attr_health_info)
            assert health_info_dict[DEVICE_NAME]["health_state"] == "DEGRADED"
            assert health_info_dict[DEVICE_NAME]["timestamp"] != ""
            assert health_info_dict[DEVICE_NAME]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is DEGRADED"
            assert ("packet_error", "1 packet errors detected. Expected 0") in health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["messages"].items()

    def test_healthinfo_failed(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        wib_status = {
            "link_failure": False,
            "buffer_overflow": False,
            "loss_of_signal": 0,
            "error": False,
            "loss_of_signal_seconds": 0,
            "meta_band_id": 1,
            "meta_dish_id": 1,
            "rx_sample_rate": 3960000000,
            "meta_transport_sample_rate": 3960000000,
            "packet_error": True,
            "packet_error_count": 2,
            "packet_drop": False,
            "packet_drop_count": 0,
            "rx_packet_rate": 1500000,
            "expected_sample_rate": 3960000000,
        }

        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create=True,
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.FAILED

            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info != ""

            health_info_dict = json.loads(attr_health_info)
            assert health_info_dict[DEVICE_NAME]["health_state"] == "FAILED"
            assert health_info_dict[DEVICE_NAME]["timestamp"] != ""
            assert health_info_dict[DEVICE_NAME]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is FAILED"
            assert ("packet_error", "2 packet errors detected. Expected 0") in health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["messages"].items()

    def test_healthinfo_update_given_same_health_state(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        wib_status = {
            "link_failure": False,
            "buffer_overflow": False,
            "loss_of_signal": 0,
            "error": False,
            "loss_of_signal_seconds": 0,
            "meta_band_id": 1,
            "meta_dish_id": 1,
            "rx_sample_rate": 3960000000,
            "meta_transport_sample_rate": 3960000000,
            "packet_error": True,
            "packet_error_count": 1,
            "packet_drop": False,
            "packet_drop_count": 0,
            "rx_packet_rate": 1500000,
            "expected_sample_rate": 3960000000,
        }

        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create=True,
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.DEGRADED

            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info != ""

            health_info_dict = json.loads(attr_health_info)
            assert health_info_dict[DEVICE_NAME]["health_state"] == "DEGRADED"

            wib_timestamp = health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["timestamp"]
            assert wib_timestamp != ""

            assert health_info_dict[DEVICE_NAME]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is DEGRADED"
            assert ("packet_error", "1 packet errors detected. Expected 0") in health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["messages"].items()
            assert ("packet_drop", "1 dropped packets detected. Expected 0") not in health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["messages"].items()

        wib_status = {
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
            "packet_drop": True,
            "packet_drop_count": 1,
            "rx_packet_rate": 1500000,
            "expected_sample_rate": 3960000000,
        }

        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create=True,
        ):
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.DEGRADED

            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info != ""

            health_info_dict = json.loads(attr_health_info)
            assert health_info_dict[DEVICE_NAME]["health_state"] == "DEGRADED"
            assert health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["timestamp"] > wib_timestamp
            assert health_info_dict[DEVICE_NAME]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is DEGRADED"
            assert ("packet_error", "1 packet errors detected. Expected 0") not in health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["messages"].items()
            assert ("packet_drop", "1 dropped packets detected. Expected 0") in health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["messages"].items()

    def test_healthinfo_child_rollup_and_recovery(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        wib_status = {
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
            "packet_drop": True,
            "packet_drop_count": 1,
            "rx_packet_rate": 1500000,
            "expected_sample_rate": 3960000000,
        }
        ftile_status = FtileEthernetStatus(rx_mac=FtileEthernetMacStats(broadcast=FtileEthernetCastStats(data_err=2))).to_dict()

        # Both FTile and WIB have health issues
        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
                return_value=wib_status,
                create=True,
            ),
            mock.patch("ska_mid_cbf_fhs_common.ip_blocks.ftile_ethernet.ftile_ethernet_simulator.FtileEthernetSimulator.status", return_value=ftile_status),
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.FAILED

            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info != ""

            health_info_dict = json.loads(attr_health_info)
            assert health_info_dict[DEVICE_NAME]["health_state"] == "FAILED"

            wib_timestamp = health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["timestamp"]
            ftile_timestamp = health_info_dict[DEVICE_NAME]["Ethernet200Gb"]["timestamp"]
            assert wib_timestamp != ""
            assert ftile_timestamp != ""

            assert health_info_dict[DEVICE_NAME]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is DEGRADED"
            assert health_info_dict[DEVICE_NAME]["messages"]["Ethernet200Gb"] == "Ethernet200Gb IP block health state is FAILED"
            assert ("packet_drop", "1 dropped packets detected. Expected 0") in health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["messages"].items()
            assert ("rx_mac_broadcast_data_err", "Stats reported 2 data errors") in health_info_dict[DEVICE_NAME]["Ethernet200Gb"]["messages"].items()

        ftile_status = FtileEthernetStatus().to_dict()

        # FTile issue recovered, WIB issue remains
        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
                return_value=wib_status,
                create=True,
            ),
            mock.patch("ska_mid_cbf_fhs_common.ip_blocks.ftile_ethernet.ftile_ethernet_simulator.FtileEthernetSimulator.status", return_value=ftile_status),
        ):
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.DEGRADED

            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info != ""

            health_info_dict = json.loads(attr_health_info)
            assert health_info_dict[DEVICE_NAME]["health_state"] == "DEGRADED"
            assert health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["timestamp"] == wib_timestamp

            assert "Ethernet200Gb" not in health_info_dict[DEVICE_NAME]
            assert "Ethernet200Gb" not in health_info_dict[DEVICE_NAME]["messages"]

            assert health_info_dict[DEVICE_NAME]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is DEGRADED"
            assert ("packet_drop", "1 dropped packets detected. Expected 0") in health_info_dict[DEVICE_NAME]["WidebandInputBuffer"]["messages"].items()

        wib_status = {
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

        # All issues recovered
        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
                return_value=wib_status,
                create=True,
            ),
            mock.patch("ska_mid_cbf_fhs_common.ip_blocks.ftile_ethernet.ftile_ethernet_simulator.FtileEthernetSimulator.status", return_value=ftile_status),
        ):
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.OK

            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info == ""

    def test_eth_healthstate_ignored_when_using_vcc_bite(self, vcc_all_bands_device: tango.DeviceProxy, vcc_all_bands_event_tracer: TangoEventTracer):
        eth_status = FtileEthernetStatus(rx_mac=FtileEthernetMacStats(multicast=FtileEthernetCastStats(data_err=9999))).to_dict()

        with mock.patch(
            "ska_mid_cbf_fhs_common.FtileEthernetSimulator.status",
            return_value=eth_status,
            create=True,
        ):
            self.run_configure_scan(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.FAILED
            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info != ""

            health_info_dict = json.loads(attr_health_info)
            assert "Ethernet200Gb" in health_info_dict[DEVICE_NAME]

            self.run_configure_vcc_bite(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureVCCBite",
                passing_result_codes=[ResultCode.OK],
            )
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.OK
            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info == ""

            self.run_deconfigure_vcc_bite(vcc_all_bands_device)
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "DeconfigureVCCBite",
                passing_result_codes=[ResultCode.OK],
            )
            time.sleep(1.5)
            assert vcc_all_bands_device.healthState == HealthState.FAILED
            attr_health_info = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo")
            assert attr_health_info != ""

            health_info_dict = json.loads(attr_health_info)
            assert "Ethernet200Gb" in health_info_dict[DEVICE_NAME]

    def test_power_meter_polling_no_gain_results_in_averaged_values_success(
        self,
        vcc_all_bands_device: tango.DeviceProxy,
        vcc_all_bands_event_tracer: TangoEventTracer,
    ):
        def mock_status(slf, clear: bool = False):
            if getattr(slf, "iter", 0) == 0:
                setattr(slf, "iter", 1)
                return {
                    "timestamp": 0,
                    "avg_power_pol_x": 0.5,
                    "avg_power_pol_y": 0.5,
                    "nd_on_power_pol_x": 0.5,
                    "nd_on_power_pol_y": 0.5,
                    "nd_off_power_pol_x": 0.5,
                    "nd_off_power_pol_y": 0.5,
                    "nd_trn_power_pol_x": 0.5,
                    "nd_trn_power_pol_y": 0.5,
                    "flag": False,
                    "overflow": 0,
                    "measured_sample_fraction": 0.5,
                    "flagged_sample_fraction": 0.0,
                }
            else:
                setattr(slf, "iter", 0)
                return {
                    "timestamp": 0,
                    "avg_power_pol_x": 0.9,
                    "avg_power_pol_y": 0.8,
                    "nd_on_power_pol_x": 0.7,
                    "nd_on_power_pol_y": 0.6,
                    "nd_off_power_pol_x": 0.4,
                    "nd_off_power_pol_y": 0.3,
                    "nd_trn_power_pol_x": 0.2,
                    "nd_trn_power_pol_y": 0.1,
                    "flag": False,
                    "overflow": 0,
                    "measured_sample_fraction": 0.5,
                    "flagged_sample_fraction": 0.0,
                }

        with mock.patch(
            "ska_mid_cbf_fhs_common.WidebandPowerMeterSimulator.status",
            side_effect=mock_status,
            autospec=True,
            create=True,
        ):
            # band 5
            self.run_configure_scan(vcc_all_bands_device, config_file_path="tests/test_data/command_inputs/configure_scan_pwr_nogain.json")
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.OK],
            )
            time.sleep(8)

            wb_power1 = vcc_all_bands_device.read_attribute("widebandPower1").value
            wb_power2 = vcc_all_bands_device.read_attribute("widebandPower2").value
            fs_power_total = vcc_all_bands_device.read_attribute("vccPower").value
            fs_power_on = vcc_all_bands_device.read_attribute("ndOnPower").value
            fs_power_off = vcc_all_bands_device.read_attribute("ndOffPower").value
            headrooms = vcc_all_bands_device.read_attribute("headrooms").value
            wb_offset = vcc_all_bands_device.read_attribute("wbDbOffset").value
            fs_offset = vcc_all_bands_device.read_attribute("fsDbOffset").value

            for wb_power in (wb_power1, wb_power2):
                self._pwr_assert(False, "off", "X", "between", wb_power[0][0], PWR_0_4_DB, PWR_0_5_DB, wb_offset)
                self._pwr_assert(False, "on", "X", "between", wb_power[0][1], PWR_0_5_DB, PWR_0_7_DB, wb_offset)
                self._pwr_assert(False, "total", "X", "between", wb_power[0][2], PWR_0_5_DB, PWR_0_9_DB, wb_offset)
                self._pwr_assert(False, "off", "Y", "between", wb_power[1][0], PWR_0_3_DB, PWR_0_5_DB, wb_offset)
                self._pwr_assert(False, "on", "Y", "between", wb_power[1][1], PWR_0_5_DB, PWR_0_6_DB, wb_offset)
                self._pwr_assert(False, "total", "Y", "between", wb_power[1][2], PWR_0_5_DB, PWR_0_8_DB, wb_offset)

            for fs_id in range(1, 6):
                fs_idx = fs_id - 1
                self._pwr_assert(True, "off", "X", "between", fs_power_off[0][fs_idx], PWR_0_4_DB, PWR_0_5_DB, fs_offset, fs_id)
                self._pwr_assert(True, "on", "X", "between", fs_power_on[0][fs_idx], PWR_0_5_DB, PWR_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "total", "X", "between", fs_power_total[0][fs_idx], PWR_0_5_DB, PWR_0_9_DB, fs_offset, fs_id)
                self._pwr_assert(True, "off", "Y", "between", fs_power_off[1][fs_idx], PWR_0_3_DB, PWR_0_5_DB, fs_offset, fs_id)
                self._pwr_assert(True, "on", "Y", "between", fs_power_on[1][fs_idx], PWR_0_5_DB, PWR_0_6_DB, fs_offset, fs_id)
                self._pwr_assert(True, "total", "Y", "between", fs_power_total[1][fs_idx], PWR_0_5_DB, PWR_0_8_DB, fs_offset, fs_id)

                self._pwr_assert(True, "headroom", "X", "exactly", headrooms[0][fs_idx], -fs_power_total[0][fs_idx] - fs_offset, fs_id=fs_id)
                self._pwr_assert(True, "headroom", "Y", "exactly", headrooms[1][fs_idx], -fs_power_total[1][fs_idx] - fs_offset, fs_id=fs_id)

            for fs_id in range(6, 9):
                fs_idx = fs_id - 1
                self._pwr_assert(True, "off", "X", "oneof", fs_power_off[0][fs_idx], PWR_0_4_DB, PWR_0_5_DB, fs_offset, fs_id)
                self._pwr_assert(True, "on", "X", "oneof", fs_power_on[0][fs_idx], PWR_0_5_DB, PWR_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "total", "X", "oneof", fs_power_total[0][fs_idx], PWR_0_5_DB, PWR_0_9_DB, fs_offset, fs_id)
                self._pwr_assert(True, "off", "Y", "oneof", fs_power_off[1][fs_idx], PWR_0_3_DB, PWR_0_5_DB, fs_offset, fs_id)
                self._pwr_assert(True, "on", "Y", "oneof", fs_power_on[1][fs_idx], PWR_0_5_DB, PWR_0_6_DB, fs_offset, fs_id)
                self._pwr_assert(True, "total", "Y", "oneof", fs_power_total[1][fs_idx], PWR_0_5_DB, PWR_0_8_DB, fs_offset, fs_id)

                self._pwr_assert(True, "headroom", "X", "exactly", headrooms[0][fs_idx], -fs_power_total[0][fs_idx] - fs_offset, fs_id=fs_id)
                self._pwr_assert(True, "headroom", "Y", "exactly", headrooms[1][fs_idx], -fs_power_total[1][fs_idx] - fs_offset, fs_id=fs_id)

    def test_power_meter_polling_with_gain_results_in_averaged_backed_out_values_success(
        self,
        vcc_all_bands_device: tango.DeviceProxy,
        vcc_all_bands_event_tracer: TangoEventTracer,
    ):
        def mock_status(slf, clear: bool = False):
            if getattr(slf, "iter", 0) == 0:
                setattr(slf, "iter", 1)
                return {
                    "timestamp": 0,
                    "avg_power_pol_x": 0.5,
                    "avg_power_pol_y": 0.5,
                    "nd_on_power_pol_x": 0.5,
                    "nd_on_power_pol_y": 0.5,
                    "nd_off_power_pol_x": 0.5,
                    "nd_off_power_pol_y": 0.5,
                    "nd_trn_power_pol_x": 0.5,
                    "nd_trn_power_pol_y": 0.5,
                    "flag": False,
                    "overflow": 0,
                    "measured_sample_fraction": 0.5,
                    "flagged_sample_fraction": 0.0,
                }
            else:
                setattr(slf, "iter", 0)
                return {
                    "timestamp": 0,
                    "avg_power_pol_x": 0.9,
                    "avg_power_pol_y": 0.8,
                    "nd_on_power_pol_x": 0.7,
                    "nd_on_power_pol_y": 0.6,
                    "nd_off_power_pol_x": 0.4,
                    "nd_off_power_pol_y": 0.3,
                    "nd_trn_power_pol_x": 0.2,
                    "nd_trn_power_pol_y": 0.1,
                    "flag": False,
                    "overflow": 0,
                    "measured_sample_fraction": 0.5,
                    "flagged_sample_fraction": 0.0,
                }

        with mock.patch(
            "ska_mid_cbf_fhs_common.WidebandPowerMeterSimulator.status",
            side_effect=mock_status,
            autospec=True,
            create=True,
        ):
            # band 2
            self.run_configure_scan(vcc_all_bands_device, config_file_path="tests/test_data/command_inputs/configure_scan_pwr_gain.json")
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.OK],
            )
            time.sleep(8)

            wb_power1 = vcc_all_bands_device.read_attribute("widebandPower1").value
            wb_power2 = vcc_all_bands_device.read_attribute("widebandPower2").value
            fs_power_total = vcc_all_bands_device.read_attribute("vccPower").value
            fs_power_on = vcc_all_bands_device.read_attribute("ndOnPower").value
            fs_power_off = vcc_all_bands_device.read_attribute("ndOffPower").value
            headrooms = vcc_all_bands_device.read_attribute("headrooms").value
            wb_offset = vcc_all_bands_device.read_attribute("wbDbOffset").value
            fs_offset = vcc_all_bands_device.read_attribute("fsDbOffset").value

            self._pwr_assert(False, "off", "X", "between", wb_power1[0][0], PWR_0_4_DB, PWR_0_5_DB, wb_offset)
            self._pwr_assert(False, "on", "X", "between", wb_power1[0][1], PWR_0_5_DB, PWR_0_7_DB, wb_offset)
            self._pwr_assert(False, "total", "X", "between", wb_power1[0][2], PWR_0_5_DB, PWR_0_9_DB, wb_offset)
            self._pwr_assert(False, "off", "Y", "between", wb_power1[1][0], PWR_0_3_DB, PWR_0_5_DB, wb_offset)
            self._pwr_assert(False, "on", "Y", "between", wb_power1[1][1], PWR_0_5_DB, PWR_0_6_DB, wb_offset)
            self._pwr_assert(False, "total", "Y", "between", wb_power1[1][2], PWR_0_5_DB, PWR_0_8_DB, wb_offset)

            self._pwr_assert(False, "off", "X", "exactly", wb_power2[0][0], nan)
            self._pwr_assert(False, "on", "X", "exactly", wb_power2[0][1], nan)
            self._pwr_assert(False, "total", "X", "exactly", wb_power2[0][2], nan)
            self._pwr_assert(False, "off", "Y", "exactly", wb_power2[1][0], nan)
            self._pwr_assert(False, "on", "Y", "exactly", wb_power2[1][1], nan)
            self._pwr_assert(False, "total", "Y", "exactly", wb_power2[1][2], nan)

            for fs_id in range(9, 14):
                fs_idx = fs_id - 9
                self._pwr_assert(True, "off", "X", "between", fs_power_off[0][fs_idx], PWR_0_4_BO_0_7_DB, PWR_0_5_BO_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "on", "X", "between", fs_power_on[0][fs_idx], PWR_0_5_BO_0_7_DB, PWR_0_7_BO_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "total", "X", "between", fs_power_total[0][fs_idx], PWR_0_5_BO_0_7_DB, PWR_0_9_BO_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "off", "Y", "between", fs_power_off[1][fs_idx], PWR_0_3_BO_0_7_DB, PWR_0_5_BO_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "on", "Y", "between", fs_power_on[1][fs_idx], PWR_0_5_BO_0_7_DB, PWR_0_6_BO_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "total", "Y", "between", fs_power_total[1][fs_idx], PWR_0_5_BO_0_7_DB, PWR_0_8_BO_0_7_DB, fs_offset, fs_id)

                self._pwr_assert(True, "headroom", "X", "between", headrooms[0][fs_idx], -PWR_0_9_DB, -PWR_0_5_DB, fs_id=fs_id)
                self._pwr_assert(True, "headroom", "Y", "between", headrooms[1][fs_idx], -PWR_0_8_DB, -PWR_0_5_DB, fs_id=fs_id)

            for fs_id in range(14, 17):
                fs_idx = fs_id - 9
                self._pwr_assert(True, "off", "X", "oneof", fs_power_off[0][fs_idx], PWR_0_4_BO_0_7_DB, PWR_0_5_BO_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "on", "X", "oneof", fs_power_on[0][fs_idx], PWR_0_5_BO_0_7_DB, PWR_0_7_BO_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "total", "X", "oneof", fs_power_total[0][fs_idx], PWR_0_5_BO_0_7_DB, PWR_0_9_BO_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "off", "Y", "oneof", fs_power_off[1][fs_idx], PWR_0_3_BO_0_7_DB, PWR_0_5_BO_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "on", "Y", "oneof", fs_power_on[1][fs_idx], PWR_0_5_BO_0_7_DB, PWR_0_6_BO_0_7_DB, fs_offset, fs_id)
                self._pwr_assert(True, "total", "Y", "oneof", fs_power_total[1][fs_idx], PWR_0_5_BO_0_7_DB, PWR_0_8_BO_0_7_DB, fs_offset, fs_id)

                self._pwr_assert(True, "headroom", "X", "oneof", headrooms[0][fs_idx], -PWR_0_9_DB, -PWR_0_5_DB, fs_id=fs_id)
                self._pwr_assert(True, "headroom", "Y", "oneof", headrooms[1][fs_idx], -PWR_0_8_DB, -PWR_0_5_DB, fs_id=fs_id)

    def test_power_meter_polling_no_accumulation_if_no_measurements(
        self,
        vcc_all_bands_device: tango.DeviceProxy,
        vcc_all_bands_event_tracer: TangoEventTracer,
    ):
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VccControllerGRPCClientSim.read_power",
            return_value=None,
        ):
            # band 5
            self.run_configure_scan(vcc_all_bands_device, config_file_path="tests/test_data/command_inputs/configure_scan_pwr_nogain.json")
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.OK],
            )
            time.sleep(4)

            wb_power1 = vcc_all_bands_device.read_attribute("widebandPower1").value
            wb_power2 = vcc_all_bands_device.read_attribute("widebandPower2").value
            fs_power_total = vcc_all_bands_device.read_attribute("vccPower").value
            fs_power_on = vcc_all_bands_device.read_attribute("ndOnPower").value
            fs_power_off = vcc_all_bands_device.read_attribute("ndOffPower").value
            headrooms = vcc_all_bands_device.read_attribute("headrooms").value

            for wb_power in (wb_power1, wb_power2):
                self._pwr_assert(False, "off", "X", "exactly", wb_power[0][0], nan)
                self._pwr_assert(False, "on", "X", "exactly", wb_power[0][1], nan)
                self._pwr_assert(False, "total", "X", "exactly", wb_power[0][2], nan)
                self._pwr_assert(False, "off", "Y", "exactly", wb_power[1][0], nan)
                self._pwr_assert(False, "on", "Y", "exactly", wb_power[1][1], nan)
                self._pwr_assert(False, "total", "Y", "exactly", wb_power[1][2], nan)

            assert len(fs_power_off[0]) == 0
            assert len(fs_power_on[0]) == 0
            assert len(fs_power_total[0]) == 0
            assert len(headrooms[0]) == 0
            assert len(headrooms[1]) == 0

    @pytest.mark.xdist_group("long7")
    def test_power_meter_polling_all_nan_results_in_nan(
        self,
        vcc_all_bands_device: tango.DeviceProxy,
        vcc_all_bands_event_tracer: TangoEventTracer,
    ):
        with mock.patch(
            "ska_mid_cbf_fhs_common.WidebandPowerMeterSimulator.status",
            return_value={
                "timestamp": 0,
                "avg_power_pol_x": nan,
                "avg_power_pol_y": nan,
                "nd_on_power_pol_x": nan,
                "nd_on_power_pol_y": nan,
                "nd_off_power_pol_x": nan,
                "nd_off_power_pol_y": nan,
                "nd_trn_power_pol_x": nan,
                "nd_trn_power_pol_y": nan,
                "flag": False,
                "overflow": 0,
                "measured_sample_fraction": 0.5,
                "flagged_sample_fraction": 0.0,
            },
            create=True,
        ):
            # band 5
            self.run_configure_scan(vcc_all_bands_device, config_file_path="tests/test_data/command_inputs/configure_scan_pwr_nogain.json")
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.OK],
            )
            time.sleep(4)

            wb_power1 = vcc_all_bands_device.read_attribute("widebandPower1").value
            wb_power2 = vcc_all_bands_device.read_attribute("widebandPower2").value
            fs_power_total = vcc_all_bands_device.read_attribute("vccPower").value
            fs_power_on = vcc_all_bands_device.read_attribute("ndOnPower").value
            fs_power_off = vcc_all_bands_device.read_attribute("ndOffPower").value
            headrooms = vcc_all_bands_device.read_attribute("headrooms").value

            for wb_power in (wb_power1, wb_power2):
                self._pwr_assert(False, "off", "X", "exactly", wb_power[0][0], nan)
                self._pwr_assert(False, "on", "X", "exactly", wb_power[0][1], nan)
                self._pwr_assert(False, "total", "X", "exactly", wb_power[0][2], nan)
                self._pwr_assert(False, "off", "Y", "exactly", wb_power[1][0], nan)
                self._pwr_assert(False, "on", "Y", "exactly", wb_power[1][1], nan)
                self._pwr_assert(False, "total", "Y", "exactly", wb_power[1][2], nan)

            for fs_id in range(1, 9):
                fs_idx = fs_id - 1
                self._pwr_assert(True, "off", "X", "exactly", fs_power_off[0][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "on", "X", "exactly", fs_power_on[0][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "total", "X", "exactly", fs_power_total[0][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "off", "Y", "exactly", fs_power_off[1][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "on", "Y", "exactly", fs_power_on[1][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "total", "Y", "exactly", fs_power_total[1][fs_idx], nan, fs_id=fs_id)

                self._pwr_assert(True, "headroom", "X", "exactly", headrooms[0][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "headroom", "Y", "exactly", headrooms[1][fs_idx], nan, fs_id=fs_id)

    @pytest.mark.xdist_group("long7")
    def test_power_meter_polling_partial_nan_results_in_nan(
        self,
        vcc_all_bands_device: tango.DeviceProxy,
        vcc_all_bands_event_tracer: TangoEventTracer,
    ):
        def mock_status(slf, clear: bool = False):
            if getattr(slf, "iter", 0) == 0:
                setattr(slf, "iter", 1)
                return {
                    "timestamp": 0,
                    "avg_power_pol_x": nan,
                    "avg_power_pol_y": nan,
                    "nd_on_power_pol_x": nan,
                    "nd_on_power_pol_y": nan,
                    "nd_off_power_pol_x": nan,
                    "nd_off_power_pol_y": nan,
                    "nd_trn_power_pol_x": nan,
                    "nd_trn_power_pol_y": nan,
                    "flag": False,
                    "overflow": 0,
                    "measured_sample_fraction": 0.5,
                    "flagged_sample_fraction": 0.0,
                }
            else:
                setattr(slf, "iter", 0)
                return {
                    "timestamp": 0,
                    "avg_power_pol_x": 0.5,
                    "avg_power_pol_y": 0.5,
                    "nd_on_power_pol_x": 0.5,
                    "nd_on_power_pol_y": 0.5,
                    "nd_off_power_pol_x": 0.5,
                    "nd_off_power_pol_y": 0.5,
                    "nd_trn_power_pol_x": 0.5,
                    "nd_trn_power_pol_y": 0.5,
                    "flag": False,
                    "overflow": 0,
                    "measured_sample_fraction": 0.5,
                    "flagged_sample_fraction": 0.0,
                }

        with mock.patch(
            "ska_mid_cbf_fhs_common.WidebandPowerMeterSimulator.status",
            side_effect=mock_status,
            autospec=True,
            create=True,
        ):
            # band 5
            self.run_configure_scan(vcc_all_bands_device, config_file_path="tests/test_data/command_inputs/configure_scan_pwr_nogain.json")
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.OK],
            )
            time.sleep(4)

            wb_power1 = vcc_all_bands_device.read_attribute("widebandPower1").value
            wb_power2 = vcc_all_bands_device.read_attribute("widebandPower2").value
            fs_power_total = vcc_all_bands_device.read_attribute("vccPower").value
            fs_power_on = vcc_all_bands_device.read_attribute("ndOnPower").value
            fs_power_off = vcc_all_bands_device.read_attribute("ndOffPower").value
            headrooms = vcc_all_bands_device.read_attribute("headrooms").value

            for wb_power in (wb_power1, wb_power2):
                self._pwr_assert(False, "off", "X", "exactly", wb_power[0][0], nan)
                self._pwr_assert(False, "on", "X", "exactly", wb_power[0][1], nan)
                self._pwr_assert(False, "total", "X", "exactly", wb_power[0][2], nan)
                self._pwr_assert(False, "off", "Y", "exactly", wb_power[1][0], nan)
                self._pwr_assert(False, "on", "Y", "exactly", wb_power[1][1], nan)
                self._pwr_assert(False, "total", "Y", "exactly", wb_power[1][2], nan)

            for fs_id in range(1, 9):
                fs_idx = fs_id - 1
                self._pwr_assert(True, "off", "X", "exactly", fs_power_off[0][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "on", "X", "exactly", fs_power_on[0][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "total", "X", "exactly", fs_power_total[0][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "off", "Y", "exactly", fs_power_off[1][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "on", "Y", "exactly", fs_power_on[1][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "total", "Y", "exactly", fs_power_total[1][fs_idx], nan, fs_id=fs_id)

                self._pwr_assert(True, "headroom", "X", "exactly", headrooms[0][fs_idx], nan, fs_id=fs_id)
                self._pwr_assert(True, "headroom", "Y", "exactly", headrooms[1][fs_idx], nan, fs_id=fs_id)

    def test_power_meter_polling_exception(
        self,
        vcc_all_bands_device: tango.DeviceProxy,
        vcc_all_bands_event_tracer: TangoEventTracer,
    ):
        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VccControllerGRPCClientSim.read_power",
                side_effect=Exception("mock_exc"),
            ),
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager.log_exception",
            ) as mock_log_exc,
        ):
            # band 5
            self.run_configure_scan(vcc_all_bands_device, config_file_path="tests/test_data/command_inputs/configure_scan_pwr_nogain.json")
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.OK],
            )
            time.sleep(4)

            mock_log_exc.assert_called()

            wb_power1 = vcc_all_bands_device.read_attribute("widebandPower1").value
            wb_power2 = vcc_all_bands_device.read_attribute("widebandPower2").value
            fs_power_total = vcc_all_bands_device.read_attribute("vccPower").value
            fs_power_on = vcc_all_bands_device.read_attribute("ndOnPower").value
            fs_power_off = vcc_all_bands_device.read_attribute("ndOffPower").value
            headrooms = vcc_all_bands_device.read_attribute("headrooms").value

            for wb_power in (wb_power1, wb_power2):
                self._pwr_assert(False, "off", "X", "exactly", wb_power[0][0], nan)
                self._pwr_assert(False, "on", "X", "exactly", wb_power[0][1], nan)
                self._pwr_assert(False, "total", "X", "exactly", wb_power[0][2], nan)
                self._pwr_assert(False, "off", "Y", "exactly", wb_power[1][0], nan)
                self._pwr_assert(False, "on", "Y", "exactly", wb_power[1][1], nan)
                self._pwr_assert(False, "total", "Y", "exactly", wb_power[1][2], nan)

            assert len(fs_power_off[0]) == 0
            assert len(fs_power_on[0]) == 0
            assert len(fs_power_total[0]) == 0
            assert len(headrooms[0]) == 0
            assert len(headrooms[1]) == 0

    def test_wideband_power_default_attributes(self, vcc_all_bands_device: tango.DeviceProxy):
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager.current_power",
            new_callable=mock.PropertyMock,
            return_value={},
            create=True,
        ):
            assert isnan(vcc_all_bands_device.read_attribute("widebandPower1").value[0][0])
            assert isnan(vcc_all_bands_device.read_attribute("widebandPower2").value[0][0])

    def test_read_emulated_power_ok(self, mock_component_manager: VCCAllBandsComponentManager, logger: logging.Logger):
        emu_sim = WidebandPowerMeterSimulator("null", logger)
        emu_status = WidebandPowerMeterStatus.from_dict(emu_sim.status())
        with (
            mock.patch.object(
                emu_sim,
                "status",
                lambda *_, **__: emu_status,
                create=True,
            ),
            mock.patch.object(
                mock_component_manager,
                "wideband_power_meters",
                {id: emu_sim for id in itertools.chain(VCCBandGroup, range(1, 27))},
                create=True,
            ),
        ):
            pwr = mock_component_manager._read_emulated_power()
            assert pwr.timestamp >= 0.0

    def test_emulation_mode_reads_emulated_power(
        self,
        vcc_all_bands_device: tango.DeviceProxy,
        vcc_all_bands_event_tracer: TangoEventTracer,
    ):
        with (
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VccControllerGRPCClientSim.read_power",
            ) as mock_read_grpc_power,
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager._read_emulated_power",
            ) as mock_read_emu_power,
            mock.patch(
                "ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_component_manager.VCCAllBandsComponentManager.emulation_mode",
                new_callable=mock.PropertyMock,
                return_value=True,
                create=True,
            ),
        ):
            self.run_configure_scan(vcc_all_bands_device, config_file_path="tests/test_data/command_inputs/configure_scan_pwr_nogain.json")
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
                passing_result_codes=[ResultCode.OK],
            )
            time.sleep(3)
            mock_read_grpc_power.assert_not_called()
            mock_read_emu_power.assert_called()

    def _pwr_assert(
        self,
        is_fs: bool,
        pwr_type: Literal["total", "on", "off", "headroom"],
        pol: Literal["X", "Y"],
        expectation_type: Literal["between", "oneof", "exactly"],
        result: FloatLike,
        exp_bound1: FloatLike,
        exp_bound2: FloatLike | None = None,
        offset: FloatLike = 0.0,
        fs_id: int = 1,
    ):
        if expectation_type != "exactly" and exp_bound2 is None:
            pytest.fail(f"Failed to construct power assertion: no second bound provided for expectation type `{expectation_type}`")
        if not isnan(result):
            result = result + offset
        exp_lower, exp_upper = (exp_bound1, exp_bound2) if exp_bound2 is not None and exp_bound2 > exp_bound1 else (exp_bound2, exp_bound1)
        meter_str = f"FS {fs_id}" if is_fs else "WB"
        type_str = "TOTAL power" if pwr_type == "total" else "ND-ON power" if pwr_type == "on" else "ND-OFF power" if pwr_type == "off" else "HEADROOM"
        base_msg = f"{meter_str} pol{pol} {type_str} was: {round(result, 8)}, expected to be"
        match expectation_type:
            case "between":
                assert exp_lower < result < exp_upper, f"{base_msg} between: {round(exp_lower, 8)}, {round(exp_upper, 8)}"
            case "oneof":
                assert result == pytest.approx(exp_lower) or result == pytest.approx(exp_upper), (
                    f"{base_msg} one of: {round(exp_lower, 8)}, {round(exp_upper, 8)}"
                )
            case _:
                if isnan(exp_bound1):
                    assert isnan(result), f"{base_msg}: {exp_bound1}"
                else:
                    assert result == pytest.approx(exp_bound1), f"{base_msg}: {round(exp_bound1, 8)}"
