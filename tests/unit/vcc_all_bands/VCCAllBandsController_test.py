from base64 import b64encode
from collections.abc import Generator
import json
import time
from unittest import mock
import pytest
import orjson
import os
from assertpy import assert_that
from ska_mid_cbf_fhs_common import MPFloat, DeviceTestUtils, WidebandPowerMeterStatus
import tango
from tango import DevState
from ska_control_model import HealthState, ResultCode
from ska_control_model.future import AdminMode
from ska_mid_cbf_fhs_common import ConfigurableThreadedTestTangoContextManager, LONG_RUNNING_COMMAND_RESULT_BUFFER_DEFAULT_MAX_SIZE
from ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_device import VCCAllBandsController
from ska_tango_testing.integration import TangoEventTracer
from ska_tango_testing.harness import TangoTestHarnessContext
from ska_mid_cbf_fhs_common.ip_blocks.ftile_ethernet.ftile_ethernet_manager import FtileEthernetCastStats, FtileEthernetMacStats, FtileEthernetStatus

EVENT_TIMEOUT = 30

TEST_MAPPING_PATH = "tests/test_data"


@pytest.fixture(scope="session")  # Use "session" scope for true constants
def event_timeout() -> int:
    """Event tracer timeout."""
    return 10

@pytest.fixture(name="vcc_all_bands_device")
def vcc_all_bands_device_fixture(
    test_context: TangoTestHarnessContext,
) -> tango.DeviceProxy:
    """Fixture that returns the device under test.

    Args:
        test_context (:obj:`TangoTestHarnessContext`): The context in which the tests run.

    Returns:
        :obj:`tango.DeviceProxy`: A proxy to the device under test.
    """
    return test_context.get_device("test/vccallbands/1")


@pytest.fixture(name="vcc_all_bands_event_tracer", autouse=True)
def vcc_all_bands_tango_event_tracer(
    vcc_all_bands_device: tango.DeviceProxy,
) -> Generator[TangoEventTracer, None, None]:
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
            "Ethernet200Gb": default_ip_block | {
                "ethernet_mode": "200GbE",
                "health_monitor_poll_interval": "1",
            }, 
            "B123VccOsppfbChannelizer": default_ip_block,
            "FrequencySliceSelection": default_ip_block,
            "PacketValidation": default_ip_block,
            "WidebandFrequencyShifter": default_ip_block,
            "WidebandInputBuffer": default_ip_block | {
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
            device_name="test/vccallbands/1",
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

    def test_init(self, vcc_all_bands_device: tango.DeviceProxy):
        assert vcc_all_bands_device.state() == DevState.ON

    def test_admin_mode_online(self, vcc_all_bands_device: tango.DeviceProxy):
        assert vcc_all_bands_device.adminMode == AdminMode.ONLINE

    @pytest.mark.parametrize(
        ("current_subarray", "new_subarray", "expected_result"),
        [
            pytest.param(0, 0, ResultCode.OK, id="unassign_from_unassigned_vcc_ok"),
            pytest.param(0, 1, ResultCode.OK, id="assign_to_unassigned_vcc_ok"),
            pytest.param(1, 0, ResultCode.OK, id="unassign_from_assigned_vcc_ok"),
            pytest.param(1, 2, ResultCode.REJECTED, id="assign_to_assigned_vcc_rejected"),
            pytest.param(0, 33, ResultCode.REJECTED, id="id_out_of_range_rejected"),
        ]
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
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "UpdateSubarrayMembership",
                [ResultCode.OK]
            )
            instant_fail = False
            assert_that(vcc_all_bands_event_tracer).within_timeout(
                EVENT_TIMEOUT
            ).has_change_event_occurred(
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
            instant_fail_on_non_passing_result=instant_fail
        )
        if expected_result == ResultCode.OK:
            assert_that(vcc_all_bands_event_tracer).within_timeout(
                EVENT_TIMEOUT
            ).has_change_event_occurred(
                device_name=vcc_all_bands_device,  # type: ignore[reportCallIssue]
                attribute_name="subarrayID",
                attribute_value=new_subarray,
                previous_value=current_subarray,
            )
        else:
            assert vcc_all_bands_device.subarrayID == current_subarray

    @pytest.mark.parametrize(
        ("measured_power", "headrooms_str", "expected_multipliers", "expected_result"),
        [
            pytest.param(
                [
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4
                ],
                json.dumps({"headrooms": [3.0], "transaction_id": "TEST_HEADROOMS"}),
                [
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.119360569284169805977475"),
                ],
                ResultCode.OK,
                id="default_headroom_all_measurements_equal_ok"
            ),
            pytest.param(
                [
                    0.4,
                    0.5,
                    0.6,
                    0.7,
                    0.4,
                    0.5,
                    0.6,
                    0.7,
                    0.4,
                    0.5,
                    0.6,
                    0.7,
                    0.4,
                    0.5,
                    0.6,
                    0.7,
                    0.4,
                    0.5,
                    0.6,
                    0.7
                ],
                json.dumps({"headrooms": [3.0], "transaction_id": "TEST_HEADROOMS"}),
                [
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.001186529700906718108588"),
                    MPFloat("0.9139540776458376348589872"),
                    MPFloat("0.8461570553535996445330887"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.001186529700906718108588"),
                    MPFloat("0.9139540776458376348589872"),
                    MPFloat("0.8461570553535996445330887"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.001186529700906718108588"),
                    MPFloat("0.9139540776458376348589872"),
                    MPFloat("0.8461570553535996445330887"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.001186529700906718108588"),
                    MPFloat("0.9139540776458376348589872"),
                    MPFloat("0.8461570553535996445330887"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("1.001186529700906718108588"),
                    MPFloat("0.9139540776458376348589872"),
                    MPFloat("0.8461570553535996445330887"),
                ],
                ResultCode.OK,
                id="default_headroom_differing_measurements_ok"
            ),
            pytest.param(
                [
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4
                ],
                json.dumps({"headrooms": [6.0]}),
                [
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("0.7924465962305567426010507"),
                ],
                ResultCode.OK,
                id="custom_headroom_ok"
            ),
            pytest.param(
                [
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4
                ],
                json.dumps({"headrooms": [
                    3.0,
                    6.0,
                    3.0,
                    6.0,
                    3.0,
                    6.0,
                    3.0,
                    6.0,
                    3.0,
                    6.0,
                ], 
                "transaction_id": "TEST_HEADROOMS"}),
                [
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("0.7924465962305567426010507"),
                    MPFloat("1.119360569284169805977475"),
                    MPFloat("0.7924465962305567426010507"),
                ],
                ResultCode.OK,
                id="multiple_headrooms_ok"
            ),
            pytest.param(
                [
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4
                ],
                json.dumps({"headrooms":
                [
                    3.0,
                    6.0,
                ],
                "transaction_id": "TEST_HEADROOMS"}),
                [
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                ],
                ResultCode.REJECTED,
                id="invalid_num_headrooms_rejected"
            ),
            pytest.param(
                [
                    -0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4,
                    0.4
                ],
                json.dumps({"headrooms": [3.0], "transaction_id": "TEST_HEADROOMS"}),
                [
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                    MPFloat("1.0"),
                ],
                ResultCode.FAILED,
                id="bad_power_reading_failed"
            ),
        ]
    )
    def test_auto_set_filter_gains(
        self,
        measured_power: list[float],
        headrooms_str: str,
        expected_multipliers: list[MPFloat],
        expected_result: ResultCode,
        vcc_all_bands_device: tango.DeviceProxy,
        vcc_all_bands_event_tracer: TangoEventTracer,
    ):
        headroom_dict = json.loads(headrooms_str)
        headrooms = headroom_dict.get("headrooms")
        with open("tests/test_data/device_config/vcc_all_bands.json", "r") as f:
            config_json = f.read()

        vcc_all_bands_device.command_inout("ConfigureScan", config_json)
            
        DeviceTestUtils.assert_lrc_completed(
            vcc_all_bands_device,
            vcc_all_bands_event_tracer,
            EVENT_TIMEOUT,
            "ConfigureScan",
        )

        with mock.patch(
            "ska_mid_cbf_fhs_common.ip_blocks.wideband_power_meter.wideband_power_meter_manager.WidebandPowerMeterManager.status",
            side_effect=[
                WidebandPowerMeterStatus(
                    timestamp=0,
                    avg_power_pol_x=measured_power[i],
                    avg_power_pol_y=measured_power[i + len(measured_power) // 2],
                    nd_on_power_pol_x=0,
                    nd_on_power_pol_y=0,
                    nd_off_power_pol_x=0,
                    nd_off_power_pol_y=0,
                    nd_trn_power_pol_x=0,
                    nd_trn_power_pol_y=0,
                    flag=False,
                    overflow=0,
                )
            for i in range(len(measured_power) // 2)],
            create=True,
        ):
            requested_headrooms_before = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "requestedRFIHeadroom")

            vcc_all_bands_device.command_inout("AutoSetFilterGains", headrooms_str)

            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "AutoSetFilterGains",
                [expected_result]
            )

            multipliers = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "vccGains")
            assert multipliers is not None
            assert len(multipliers) == len(expected_multipliers)
            for multiplier, expected_multiplier in zip(multipliers, expected_multipliers):
                MPFloat.assert_almosteq(multiplier, expected_multiplier, rel_tolerance=1e-12, abs_tolerance=1e-14)

            requested_headrooms_after = DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "requestedRFIHeadroom")

            expected_headrooms = headrooms if expected_result == ResultCode.OK else requested_headrooms_before
            assert len(requested_headrooms_after) == len(expected_headrooms)
            assert all(
                requested_headroom == expected_headroom
                for requested_headroom, expected_headroom in zip(requested_headrooms_after, expected_headrooms)
            )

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
            "expected_sample_rate": 3960000000
        }
                
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create = True
        ):            
            with open("tests/test_data/device_config/vcc_all_bands.json", "r") as f:
                config_json = f.read()
    
            vcc_all_bands_device.command_inout("ConfigureScan", config_json)
            
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1)   # Potentially unnecessary
            assert vcc_all_bands_device.healthState == HealthState.OK
            
            health_info_dict = {}
            if DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"):
                health_info_dict = orjson.loads(DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"))
                
            assert health_info_dict == {}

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
            "expected_sample_rate": 3960000000
        }
                
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create = True
        ):            
            with open("tests/test_data/device_config/vcc_all_bands.json", "r") as f:
                config_json = f.read()
    
            vcc_all_bands_device.command_inout("ConfigureScan", config_json)
            
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1)   # Potentially unnecessary
            assert vcc_all_bands_device.healthState == HealthState.DEGRADED
            
            health_info_dict = {}
            if DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"):
                health_info_dict = orjson.loads(DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"))

            assert health_info_dict[vcc_all_bands_device.dev_name()]["health_state"] == "DEGRADED"
            assert health_info_dict[vcc_all_bands_device.dev_name()]["timestamp"] != ""
            assert health_info_dict[vcc_all_bands_device.dev_name()]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is DEGRADED"
            assert ("packet_error", "1 packet errors detected. Expected 0") in health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["messages"].items()
            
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
            "expected_sample_rate": 3960000000
        }
               
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create = True
        ):            
            with open("tests/test_data/device_config/vcc_all_bands.json", "r") as f:
                config_json = f.read()
    
            vcc_all_bands_device.command_inout("ConfigureScan", config_json)
            
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1)   # Potentially unnecessary
            assert vcc_all_bands_device.healthState == HealthState.FAILED
            
            health_info_dict = {}
            if DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"):
                health_info_dict = orjson.loads(DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"))
                
            assert health_info_dict[vcc_all_bands_device.dev_name()]["health_state"] == "FAILED"
            assert health_info_dict[vcc_all_bands_device.dev_name()]["timestamp"] != ""
            assert health_info_dict[vcc_all_bands_device.dev_name()]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is FAILED"
            assert ("packet_error", "2 packet errors detected. Expected 0") in health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["messages"].items()
            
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
            "expected_sample_rate": 3960000000
        }
                
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create = True
        ):            
            with open("tests/test_data/device_config/vcc_all_bands.json", "r") as f:
                config_json = f.read()
    
            vcc_all_bands_device.command_inout("ConfigureScan", config_json)
            
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1)   # Potentially unnecessary
            assert vcc_all_bands_device.healthState == HealthState.DEGRADED
            
            health_info_dict = {}
            if DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"):
                health_info_dict = orjson.loads(DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"))
            
            assert health_info_dict[vcc_all_bands_device.dev_name()]["health_state"] == "DEGRADED"
            
            wib_timestamp = health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["timestamp"]
            assert wib_timestamp != ""
            
            assert health_info_dict[vcc_all_bands_device.dev_name()]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is DEGRADED"
            assert ("packet_error", "1 packet errors detected. Expected 0") in health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["messages"].items()
            assert ("packet_drop", "1 dropped packets detected. Expected 0") not in health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["messages"].items()
                    
            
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
            "expected_sample_rate": 3960000000
        }
                
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create = True
        ): 
            time.sleep(1)   # Potentially unnecessary
            assert vcc_all_bands_device.healthState == HealthState.DEGRADED
            
            health_info_dict = {}
            if DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"):
                health_info_dict = orjson.loads(DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"))
                
            assert health_info_dict[vcc_all_bands_device.dev_name()]["health_state"] == "DEGRADED"
            
            assert health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["timestamp"] > wib_timestamp
            assert health_info_dict[vcc_all_bands_device.dev_name()]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is DEGRADED"
            assert ("packet_error", "1 packet errors detected. Expected 0") not in health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["messages"].items()
            assert ("packet_drop", "1 dropped packets detected. Expected 0") in health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["messages"].items()
            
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
            "expected_sample_rate": 3960000000
        }
        ftile_status = FtileEthernetStatus(rx_mac=FtileEthernetMacStats(broadcast=FtileEthernetCastStats(data_err=2))).to_dict()
        
        # Both FTile and WIB have health issues
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create = True
        ), mock.patch(
            'ska_mid_cbf_fhs_common.ip_blocks.ftile_ethernet.ftile_ethernet_simulator.FtileEthernetSimulator.status', 
            return_value=ftile_status
        ):     
            with open("tests/test_data/device_config/vcc_all_bands.json", "r") as f:
                config_json = f.read()
    
            vcc_all_bands_device.command_inout("ConfigureScan", config_json)
            
            DeviceTestUtils.assert_lrc_completed(
                vcc_all_bands_device,
                vcc_all_bands_event_tracer,
                EVENT_TIMEOUT,
                "ConfigureScan",
            )
            time.sleep(1)   # Potentially unnecessary
            assert vcc_all_bands_device.healthState == HealthState.FAILED
            
            health_info_dict = {}
            if DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"):
                health_info_dict = orjson.loads(DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"))

            assert health_info_dict[vcc_all_bands_device.dev_name()]["health_state"] == "FAILED"
            
            wib_timestamp = health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["timestamp"]
            ftile_timestamp = health_info_dict[vcc_all_bands_device.dev_name()]["Ethernet200Gb"]["timestamp"]
            assert wib_timestamp != ""
            assert ftile_timestamp != ""
            
            assert health_info_dict[vcc_all_bands_device.dev_name()]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is DEGRADED"
            assert health_info_dict[vcc_all_bands_device.dev_name()]["messages"]["Ethernet200Gb"] == "Ethernet200Gb IP block health state is FAILED"
            assert ("packet_drop", "1 dropped packets detected. Expected 0") in health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["messages"].items()
            assert ("rx_mac_broadcast_data_err", "Stats reported 2 data errors") in health_info_dict[vcc_all_bands_device.dev_name()]["Ethernet200Gb"]["messages"].items()
        
        ftile_status = FtileEthernetStatus().to_dict()

        # FTile issue recovered, WIB issue remains   
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create = True
        ), mock.patch(
            'ska_mid_cbf_fhs_common.ip_blocks.ftile_ethernet.ftile_ethernet_simulator.FtileEthernetSimulator.status', 
            return_value=ftile_status
        ): 
            time.sleep(1)
            assert vcc_all_bands_device.healthState == HealthState.DEGRADED
            
            health_info_dict = {}
            if DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"):
                health_info_dict = orjson.loads(DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"))

            assert health_info_dict[vcc_all_bands_device.dev_name()]["health_state"] == "DEGRADED"
            
            assert health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["timestamp"] == wib_timestamp
            
            assert "Ethernet200Gb" not in health_info_dict[vcc_all_bands_device.dev_name()]
            assert "Ethernet200Gb" not in health_info_dict[vcc_all_bands_device.dev_name()]["messages"]
            
            assert health_info_dict[vcc_all_bands_device.dev_name()]["messages"]["WidebandInputBuffer"] == "WidebandInputBuffer IP block health state is DEGRADED"
            assert ("packet_drop", "1 dropped packets detected. Expected 0") in health_info_dict[vcc_all_bands_device.dev_name()]["WidebandInputBuffer"]["messages"].items()
            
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
            "expected_sample_rate": 3960000000
        }
        
        # All issues recovered
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator.WidebandInputBufferSimulator.status",
            return_value=wib_status,
            create = True
        ), mock.patch(
            'ska_mid_cbf_fhs_common.ip_blocks.ftile_ethernet.ftile_ethernet_simulator.FtileEthernetSimulator.status', 
            return_value=ftile_status
        ): 
            time.sleep(1)
            assert vcc_all_bands_device.healthState == HealthState.OK
            
            health_info_dict = {}
            if DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"):
                health_info_dict = orjson.loads(DeviceTestUtils.get_attribute_value(vcc_all_bands_device, "healthInfo"))

            assert health_info_dict == {}