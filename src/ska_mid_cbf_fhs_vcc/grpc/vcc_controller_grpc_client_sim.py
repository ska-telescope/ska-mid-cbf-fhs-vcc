from __future__ import annotations

import itertools
import logging
from typing import Any

from ska_mid_cbf_fhs_common import WidebandPowerMeterSimulator

from ska_mid_cbf_fhs_vcc.grpc.vcc_controller_grpc_client_protocol import VccControllerGRPCClientProtocol
from ska_mid_cbf_fhs_vcc.helpers.frequency_band_enums import VCCBandGroup
from ska_mid_cbf_fhs_vcc.helpers.power_measurement import VCCPowerMeasurement, VCCPowerMeasurementResponse, VCCXYPowerMeasurements


class VccControllerGRPCClientSim(VccControllerGRPCClientProtocol):
    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.wideband_power_meters = {id: WidebandPowerMeterSimulator(f"grpc_pwr_sim_{id}", logger) for id in itertools.chain(VCCBandGroup, range(1, 27))}

    def read_power(self, band: int) -> VCCPowerMeasurementResponse | None:
        """Retrieve and return power measurements from all WB and FS power meters."""
        match band:
            case 1 | 2:
                valid_bands = {VCCBandGroup.B123}
                valid_fs = range(9, 19)
            case 3 | 4:
                self.logger.error("Failed to read power measurements: Bands 3 and 4 not supported.")
                return None
            case 5 | 6:
                valid_bands = {VCCBandGroup.B123, VCCBandGroup.B45A, VCCBandGroup.B5B}
                valid_fs = range(1, 27)
            case _:
                self.logger.error(f"Failed to read power measurements: Unrecognized band: {band}.")
                return None

        resp_dict: dict[str, Any] = {"fs": {}}
        ts = -1

        for id in itertools.chain(valid_bands, valid_fs):
            pm_status = self.wideband_power_meters[id].status()
            ts = max(ts, pm_status["timestamp"])
            xy_power_measurements = VCCXYPowerMeasurements(
                x=VCCPowerMeasurement(
                    total=pm_status["avg_power_pol_x"],
                    nd_on=pm_status["nd_on_power_pol_x"],
                    nd_off=pm_status["nd_off_power_pol_x"],
                ),
                y=VCCPowerMeasurement(
                    total=pm_status["avg_power_pol_y"],
                    nd_on=pm_status["nd_on_power_pol_y"],
                    nd_off=pm_status["nd_off_power_pol_y"],
                ),
                weight=pm_status["measured_sample_fraction"],
            )
            match id:
                case VCCBandGroup.B123:
                    resp_dict["b123"] = xy_power_measurements
                case VCCBandGroup.B45A:
                    resp_dict["b45a"] = xy_power_measurements
                case VCCBandGroup.B5B:
                    resp_dict["b5b"] = xy_power_measurements
                case _:
                    resp_dict["fs"][id] = xy_power_measurements

        resp_dict["timestamp"] = ts
        return VCCPowerMeasurementResponse.from_dict(resp_dict)
