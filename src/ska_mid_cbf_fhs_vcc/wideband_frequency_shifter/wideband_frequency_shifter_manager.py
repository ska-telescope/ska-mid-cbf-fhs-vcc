from ska_mid_cbf_fhs_common import BaseIPBlockManager, FhsDataclass, Int64, UInt64

from ska_mid_cbf_fhs_vcc.wideband_frequency_shifter.wideband_frequency_shifter_simulator import WidebandFrequencyShifterSimulator


class WidebandFrequencyShifterConfig(FhsDataclass):
    transaction_id: str | None = None
    shift_frequency: Int64
    sample_rate: UInt64


##
# status class that will be populated by the APIs and returned to provide the status of Wideband frequency shifter
##
class WidebandFrequencyShifterStatus(FhsDataclass):
    shift_frequency: int | float  # TODO: remove float if emulator updated


class WidebandFrequencyShifterManager(BaseIPBlockManager[WidebandFrequencyShifterConfig, WidebandFrequencyShifterStatus]):
    """Wideband Frequency Shifter IP block manager."""

    @property
    def status_dataclass(self) -> type[WidebandFrequencyShifterStatus]:
        """:obj:`type[WidebandFrequencyShifterStatus]`: The status dataclass for the Wideband Frequency Shifter."""
        return WidebandFrequencyShifterStatus

    @property
    def simulator_api_class(self) -> type[WidebandFrequencyShifterSimulator]:
        """:obj:`type[WidebandFrequencyShifterSimulator]`: The simulator API class for the Wideband Frequency Shifter."""
        return WidebandFrequencyShifterSimulator

    def deconfigure(self, config: WidebandFrequencyShifterConfig | None = None) -> int:
        """Deconfigure the Wideband Frequency Shifter."""
        if config is None:
            return super().recover()
        return super().deconfigure(config)
