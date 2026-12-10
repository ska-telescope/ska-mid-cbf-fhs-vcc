from typing import Protocol

from ska_mid_cbf_fhs_vcc.helpers.power_measurement import VCCPowerMeasurementResponse


class VccControllerGRPCClientProtocol(Protocol):
    def read_power(self, band: int) -> VCCPowerMeasurementResponse | None: ...

    """Retrieve and return power measurements from all WB and FS power meters."""
