import time
from enum import IntEnum
from typing import Any

from ska_control_model import HealthState
from ska_mid_cbf_fhs_common import (
    BaseMonitoringIPBlockManager,
    ClearFaultsIPBlockManagerMixin,
    EmulatorApi,
    FhsDataclass,
    UInt8,
    UInt32,
    UInt64,
    convert_dish_id_uint16_to_str,
    non_blocking,
)
from ska_mid_cbf_fhs_common.services.health.dataclasses import ComponentStatus

from ska_mid_cbf_fhs_vcc.helpers.constants import (
    BER_DEGRADED_THRESHOLD,
    BER_FAILED_THRESHOLD,
    BER_MEASUREMENT_PERIOD,
    BITS_PER_SAMPLE_BAND45,
    BITS_PER_SAMPLE_BAND123,
    WIB_STOP_TIMEOUT_SEC,
)
from ska_mid_cbf_fhs_vcc.wideband_input_buffer.wideband_input_buffer_simulator import WidebandInputBufferSimulator


class WidebandInputBufferConfig(FhsDataclass):
    expected_sample_rate: UInt64
    noise_diode_transition_holdoff_seconds: float = 0.0  # TODO: remove default once emulator status updated
    expected_dish_band: UInt8
    transaction_id: str | None = None


##
# status class that will be populated by the APIs and returned to provide the status of the Wideband Input Buffer
##
class WidebandInputBufferStatus(FhsDataclass):
    receive_enable: bool = False  # TODO: remove default once emulator status updated
    state_run: bool = False
    packet_error: bool
    packet_drop: bool
    link_failure: bool
    buffer_overflow: bool
    error: bool
    firmware_band: UInt32 = 0  # TODO: remove default once emulator status updated
    stream_rate: UInt32 = 0  # TODO: remove default once emulator status updated
    packet_rate: UInt32 = 0  # TODO: remove default once emulator status updated
    noise_diode_transition_holdoff_count: UInt32 = 0  # TODO: remove default once emulator status updated
    packet_error_count: UInt32
    packet_drop_count: UInt32
    loss_of_signal: UInt32 = 0  # TODO: completely remove once emulator status updated
    loss_of_signal_seconds: UInt32
    meta_ethertype: UInt32 = 0  # TODO: remove default once emulator status updated
    meta_dish_id: UInt32
    meta_band_id: UInt32
    meta_utc_time_code: UInt32 = 0  # TODO: remove default once emulator status updated
    meta_transport_sample_rate: UInt64
    meta_hardware_source_id: UInt64 = 0  # TODO: remove default once emulator status updated
    rx_packet_rate: UInt32
    rx_sample_rate: UInt32
    expected_sample_rate: UInt32 = 0  # TODO: completely remove once emulator status updated


class WidebandInputBufferManagerState(IntEnum):
    INIT = 0
    RUNNING = 1
    RECOVERING = 2


class WidebandInputBufferManager(ClearFaultsIPBlockManagerMixin, BaseMonitoringIPBlockManager[WidebandInputBufferConfig, WidebandInputBufferStatus]):
    """Wideband Input Buffer IP block manager."""

    @property
    def status_dataclass(self) -> type[WidebandInputBufferStatus]:
        """:obj:`type[WidebandInputBufferStatus]`: The status dataclass for the Wideband Input Buffer."""
        return WidebandInputBufferStatus

    @property
    def simulator_api_class(self) -> type[WidebandInputBufferSimulator]:
        """:obj:`type[WidebandInputBufferSimulator]`: The simulator API class for the Wideband Input Buffer."""
        return WidebandInputBufferSimulator

    def _manager_specific_setup(self, **kwargs):
        self.expected_sample_rate: int | None = None
        self.expected_dish_id: str | None = None
        self.bit_error_rate = 0
        self.bit_error_rate_health_info = ComponentStatus(health_state=HealthState.UNKNOWN, message="BER data has not yet been received from the IP block.")
        self.poll_counter = 0
        self.wib_state_recovery_counter = 0
        self.state = WidebandInputBufferManagerState.INIT

    def configure(self, config: WidebandInputBufferConfig) -> int:
        """Configure the Wideband Input Buffer.

        Args:
            config (:obj:`WidebandInputBufferConfig | None`, optional): A configuration to apply, or None (no configuration). Default is None.

        Returns:
            :obj:`int`: 0 if successful, 1 otherwise.
        """
        self.expected_sample_rate = config.expected_sample_rate
        return super().configure(config)

    def deconfigure(self, config: WidebandInputBufferConfig | None = None) -> int:
        """Deconfigure the Wideband Input Buffer.

        Args:
            config (:obj:`WidebandInputBufferConfig | None`, optional): A config object to reference during deconfiguration, or None. Default is None.

        Returns:
            :obj:`int`: 0 if successful, 1 otherwise.
        """
        if config is None:
            return super().recover()
        return super().deconfigure(config)

    @non_blocking
    def start(self) -> int:
        """Start the Wideband Input Buffer and start monitoring its status for health changes.

        Returns:
            :obj:`int`: 0 if successful, 1 otherwise.
        """
        return super().start()

    # TODO: make logic generic/remove state() calls once both FW+Emu expose reset state in status
    @non_blocking
    def stop(self) -> int:
        """Stop the Wideband Input Buffer and stop monitoring its status for health changes.

        Returns:
            :obj:`int`: 0 if successful, 1 otherwise.
        """
        ret = super().stop()
        if ret != 0:
            return ret
        timeout = time.time() + WIB_STOP_TIMEOUT_SEC
        if self._emulation_mode and isinstance(self._api, EmulatorApi):
            while self._api.state() != "READY":
                if time.time() > timeout:
                    self.logger.error(f"WIB stop failure: Emulator was not in READY state within {WIB_STOP_TIMEOUT_SEC} seconds.")
                    return 1
                time.sleep(1)
        return ret

    def determine_ber_component_status(self, status: WidebandInputBufferStatus) -> ComponentStatus:
        """Determine the Bit Error Rate component status based on the provided WIB IP block status.
        Runs new checks only every 30 seconds.

        Args:
            status (:obj:`WidebandInputBufferStatus`): The status of the WIB IP block.

        Returns:
            :obj:`ComponentStatus`: The determined Bit Error Rate component status.
        """
        if self.poll_counter == 0:
            match status.meta_band_id:
                case 1 | 2 | 3:
                    self.bit_error_rate = status.packet_error_count / ((status.meta_transport_sample_rate * BITS_PER_SAMPLE_BAND123) * BER_MEASUREMENT_PERIOD)
                case 4 | 5:
                    self.bit_error_rate = status.packet_error_count / ((status.meta_transport_sample_rate * BITS_PER_SAMPLE_BAND45) * BER_MEASUREMENT_PERIOD)
                case _:
                    raise RuntimeError(f"Unrecognized band ID: {status.meta_band_id}")

            if self.bit_error_rate >= BER_FAILED_THRESHOLD:
                message = f"Bit Error Rate exceeded FAILED threshold: {self.bit_error_rate} > {BER_FAILED_THRESHOLD}"
                self.bit_error_rate_health_info = ComponentStatus(health_state=HealthState.FAILED, message=message)
                self.logger.debug(message)
            elif self.bit_error_rate >= BER_DEGRADED_THRESHOLD:
                message = f"Bit Error Rate exceeded DEGRADED threshold: {self.bit_error_rate} > {BER_DEGRADED_THRESHOLD}"
                self.bit_error_rate_health_info = ComponentStatus(health_state=HealthState.DEGRADED, message=message)
                self.logger.debug(message)
            else:
                self.bit_error_rate_health_info = ComponentStatus(health_state=HealthState.OK)

            self.clear_fault_counters()

        return self.bit_error_rate_health_info

    def determine_wib_state_component_status(self, status: WidebandInputBufferStatus) -> ComponentStatus:
        """Determine the WIB state component status based on the provided WIB IP block status.

        Checks the `state_run` field of the status to determine whether the IP block is in a running state (`True`) or a reset state (`False`).
        The component status moves to `HealthState.FAILED` if `state_run` transitions from `True` to `False` (i.e. the WIB has stopped running unexpectedly).
        If it returns to `True` for three polls in a row, the component status moves back to `HealthState.OK`.

        Args:
            status (:obj:`WidebandInputBufferStatus`): The status of the WIB IP block.

        Returns:
            :obj:`ComponentStatus`: The determined WIB state component status.
        """
        ok = True
        match self.state:
            case WidebandInputBufferManagerState.RECOVERING:
                self.wib_state_recovery_counter = (self.wib_state_recovery_counter + 1) * status.state_run
                if self.wib_state_recovery_counter == 3:
                    self.log_info(f"WIB link recovered: total loss-of-signal duration = {status.loss_of_signal_seconds} seconds")
                    self.clear_faults()
                    self.state = WidebandInputBufferManagerState.RUNNING
                    self.wib_state_recovery_counter = 0
                else:
                    ok = False
                    if self.poll_counter == 0:
                        self.log_info(f"WIB current loss-of-signal duration: {status.loss_of_signal_seconds} seconds")
            case WidebandInputBufferManagerState.INIT:
                if status.state_run:
                    self.state = WidebandInputBufferManagerState.RUNNING
            case WidebandInputBufferManagerState.RUNNING:
                if not status.state_run:
                    ok = False
                    self.state = WidebandInputBufferManagerState.RECOVERING
                    self.log_info(f"WIB is unexpectedly no longer in running state: status={status.to_json()}")
                elif status.buffer_overflow or status.link_failure:
                    self.log_warning(
                        "WIB was in running state but one or more fault flags was set: "
                        f"buffer_overflow={status.buffer_overflow}, link_failure={status.link_failure}. "
                    )
                    self.clear_faults()

        if ok:
            return ComponentStatus(health_state=HealthState.OK)
        return ComponentStatus(health_state=HealthState.FAILED, message="WIB is unexpectedly not in running state.")

    def determine_component_status_by_expected_value(
        self,
        expected_value: Any,
        actual_value: Any,
        failure_msg: str = "",
        health_on_success: HealthState = HealthState.OK,
        health_on_failure: HealthState = HealthState.FAILED,
    ) -> ComponentStatus:
        """Determine a component status based on provided expected and actual values.

        If expected_value == actual_value, move the component status to `health_on_success` (default `OK`).
        Otherwise, move it to `health_on_failure` (default `FAILED`) with an optional failure message.

        Args:
            expected_value (:obj:`Any`): The expected value.
            actual_value (:obj:`Any`): The actual value.
            failure_msg (:obj:`str`, optional): An optional message to include in the component status if the values do not match.
            health_on_success (:obj:`HealthState`): The HealthState to use in the component status if the values match. Default is `HealthState.OK`.
            health_on_failure (:obj:`HealthState`): The HealthState to use in the component status if the values do not match. Default is `HealthState.FAILED`.

        Returns:
            :obj:`ComponentStatus`: The determined component status.
        """
        if expected_value == actual_value:
            return ComponentStatus(health_state=health_on_success)
        if failure_msg:
            self.logger.error(failure_msg)
        return ComponentStatus(health_state=health_on_failure, message=failure_msg)

    def determine_component_statuses_from_ip_block_status(self, status: WidebandInputBufferStatus) -> dict[str, ComponentStatus]:
        """Determine the ComponentStatus items based on the register values retrieved from the Wideband Input Buffer IP block.
        This runs once per polling cycle.

        Args:
            status (:obj:`WidebandInputBufferStatus`): The status returned by the Wideband Input Buffer IP block's API.

        Returns:
            :obj:`dict[str, ComponentStatus]`: A dictionary mapping status items to their current ComponentStatus,
            which will be used to determine the overall health of the Wideband Input Buffer.
        """
        status_healthstates = {}

        meta_dish_id_str = convert_dish_id_uint16_to_str(status.meta_dish_id)
        status_healthstates["meta_dish_id"] = self.determine_component_status_by_expected_value(
            self.expected_dish_id,
            meta_dish_id_str,
            failure_msg=f"meta_dish_id mismatch. Expected: {self.expected_dish_id}, Actual: {meta_dish_id_str} ({status.meta_dish_id})",
        )

        status_healthstates["rx_sample_rate"] = self.determine_component_status_by_expected_value(
            self.expected_sample_rate,
            status.rx_sample_rate,
            failure_msg=f"rx_sample_rate mismatch. Expected {self.expected_sample_rate}, Actual: {status.rx_sample_rate}",
        )

        status_healthstates["meta_transport_sample_rate"] = self.determine_component_status_by_expected_value(
            self.expected_sample_rate,
            status.meta_transport_sample_rate,
            failure_msg=f"meta_transport_sample_rate mismatch. Expected {self.expected_sample_rate}, Actual: {status.meta_transport_sample_rate}",
        )

        status_healthstates["packet_error"] = self.determine_component_status_by_expected_value(
            False,
            status.packet_error,
            health_on_failure=HealthState.DEGRADED,
            failure_msg=f"{status.packet_error_count} packet errors detected. Expected 0",
        )

        status_healthstates["packet_drop"] = self.determine_component_status_by_expected_value(
            False,
            status.packet_drop,
            health_on_failure=HealthState.DEGRADED,
            failure_msg=f"{status.packet_drop_count} dropped packets detected. Expected 0",
        )

        status_healthstates["link_failure"] = self.determine_component_status_by_expected_value(
            False,
            status.link_failure,
            failure_msg=f"link_failure mismatch. Expected False, Actual: {status.link_failure}",
        )

        status_healthstates["buffer_overflow"] = self.determine_component_status_by_expected_value(
            False,
            status.buffer_overflow,
            failure_msg=f"buffer_overflow mismatch. Expected False, Actual: {status.buffer_overflow}",
        )

        status_healthstates["bit_error_rate"] = self.determine_ber_component_status(status)

        status_healthstates["wib_state"] = self.determine_wib_state_component_status(status)

        self.poll_counter = (self.poll_counter + 1) % BER_MEASUREMENT_PERIOD

        self.logger.info(f"REGISTER_STATUSES={status_healthstates}")

        return status_healthstates
