from __future__ import annotations

from math import isinf, isnan
from typing import Annotated, Any, cast, overload

from mpmath import mp, mpf
from pydantic import BeforeValidator, Field, computed_field
from ska_mid_cbf_fhs_common import FHS_MPMATH_PRECISION, FhsDataclass, FloatLike, MPFloat, UInt64, power_linear_to_db

_MPF_ZERO = MPFloat("0.0")
_MPF_ONE = MPFloat("1.0")


def _MPF_NAN_CONVERT(val, result_if_nan):
    return result_if_nan if isnan(mpval := MPFloat(val)) else mpval


def _MPF_INF_CONVERT(val, result_if_pos_inf, result_if_neg_inf):
    return (result_if_pos_inf if mpval > 0 else result_if_neg_inf) if isinf(mpval := MPFloat(val)) else mpval


_MPF_MEASUREMENT_VALIDATOR = BeforeValidator(lambda val: _MPF_NAN_CONVERT(val, _MPF_ZERO))
_MPF_WEIGHT_VALIDATOR = BeforeValidator(lambda val: _MPF_INF_CONVERT(_MPF_NAN_CONVERT(val, _MPF_ZERO), _MPF_ONE, _MPF_ZERO))


class VCCPowerMeasurement(FhsDataclass):
    total: Annotated[FloatLike, Field(ge=0, le=1, allow_inf_nan=False), _MPF_MEASUREMENT_VALIDATOR] = _MPF_ZERO
    nd_on: Annotated[FloatLike, Field(ge=0, le=1, allow_inf_nan=False), _MPF_MEASUREMENT_VALIDATOR] = _MPF_ZERO
    nd_off: Annotated[FloatLike, Field(ge=0, le=1, allow_inf_nan=False), _MPF_MEASUREMENT_VALIDATOR] = _MPF_ZERO


class VCCXYPowerMeasurements(FhsDataclass):
    x: VCCPowerMeasurement = VCCPowerMeasurement()
    y: VCCPowerMeasurement = VCCPowerMeasurement()
    weight: Annotated[FloatLike, Field(ge=0, allow_inf_nan=False), _MPF_WEIGHT_VALIDATOR] = _MPF_ONE


class VCCPowerMeasurementResponse(FhsDataclass):
    b123: VCCXYPowerMeasurements = VCCXYPowerMeasurements()
    b45a: VCCXYPowerMeasurements = VCCXYPowerMeasurements()
    b5b: VCCXYPowerMeasurements = VCCXYPowerMeasurements()
    fs: dict[int, VCCXYPowerMeasurements] = Field(default_factory=dict)
    timestamp: UInt64 = 0


class VCCAveragedPowerMeasurement(FhsDataclass):
    total: FloatLike
    nd_on: FloatLike
    nd_off: FloatLike

    def model_post_init(self, _context: Any) -> None:
        mp.dps = FHS_MPMATH_PRECISION
        self._gain: FloatLike = _MPF_ZERO

    @computed_field
    @property
    def headroom(self) -> FloatLike:
        mp.dps = FHS_MPMATH_PRECISION
        return cast(mpf, mp.fneg(self.total))

    @computed_field
    @property
    def total_backed_out(self) -> FloatLike:
        mp.dps = FHS_MPMATH_PRECISION
        return cast(mpf, mp.fsub(self.total, self._gain))

    @computed_field
    @property
    def nd_on_backed_out(self) -> FloatLike:
        mp.dps = FHS_MPMATH_PRECISION
        return cast(mpf, mp.fsub(self.nd_on, self._gain))

    @computed_field
    @property
    def nd_off_backed_out(self) -> FloatLike:
        mp.dps = FHS_MPMATH_PRECISION
        return cast(mpf, mp.fsub(self.nd_off, self._gain))

    def apply_gain(self, gain: FloatLike) -> None:
        self._gain = gain


class VCCXYAveragedPowerMeasurements(FhsDataclass):
    x: VCCAveragedPowerMeasurement
    y: VCCAveragedPowerMeasurement

    def apply_gain(self, gain_x: FloatLike, gain_y: FloatLike):
        self.x.apply_gain(gain_x)
        self.y.apply_gain(gain_y)


class VCCXYPowerAccumulator:
    """Helper class for accumulating and averaging dual-polarization power measurements."""

    @overload
    def __init__(
        self,
        x_total: FloatLike,
        x_on: FloatLike,
        x_off: FloatLike,
        y_total: FloatLike,
        y_on: FloatLike,
        y_off: FloatLike,
        weight: FloatLike,
    ): ...

    @overload
    def __init__(self): ...

    def __init__(
        self,
        x_total: FloatLike = _MPF_ZERO,
        x_on: FloatLike = _MPF_ZERO,
        x_off: FloatLike = _MPF_ZERO,
        y_total: FloatLike = _MPF_ZERO,
        y_on: FloatLike = _MPF_ZERO,
        y_off: FloatLike = _MPF_ZERO,
        weight: FloatLike = _MPF_ZERO,
    ):
        mp.dps = FHS_MPMATH_PRECISION
        self.x_total = cast(mpf, mp.fmul(x_total, weight))
        self.x_on = cast(mpf, mp.fmul(x_on, weight))
        self.x_off = cast(mpf, mp.fmul(x_off, weight))
        self.y_total = cast(mpf, mp.fmul(y_total, weight))
        self.y_on = cast(mpf, mp.fmul(y_on, weight))
        self.y_off = cast(mpf, mp.fmul(y_off, weight))
        self.weight = weight

    def accumulate(
        self,
        x_total: FloatLike,
        x_on: FloatLike,
        x_off: FloatLike,
        y_total: FloatLike,
        y_on: FloatLike,
        y_off: FloatLike,
        weight: FloatLike,
    ) -> None:
        """Add the provided power measurements to the stored accumulations.

        Args:
            x_total (:obj:`FloatLike`): Measured total power for the X polarization.
            x_on (:obj:`FloatLike`): Measured noise-diode-ON power for the X polarization.
            x_off (:obj:`FloatLike`): Measured noise-diode-OFF power for the X polarization.
            y_total (:obj:`FloatLike`): Measured total power for the Y polarization.
            y_on (:obj:`FloatLike`): Measured noise-diode-ON power for the Y polarization.
            y_off (:obj:`FloatLike`): Measured noise-diode-OFF power for the Y polarization.
            weight (:obj:`FloatLike`): Weight to apply to this set of measurements.
        """
        mp.dps = FHS_MPMATH_PRECISION
        self.x_total = cast(mpf, mp.fadd(self.x_total, mp.fmul(x_total, weight)))
        self.x_on = cast(mpf, mp.fadd(self.x_on, mp.fmul(x_on, weight)))
        self.x_off = cast(mpf, mp.fadd(self.x_off, mp.fmul(x_off, weight)))
        self.y_total = cast(mpf, mp.fadd(self.y_total, mp.fmul(y_total, weight)))
        self.y_on = cast(mpf, mp.fadd(self.y_on, mp.fmul(y_on, weight)))
        self.y_off = cast(mpf, mp.fadd(self.y_off, mp.fmul(y_off, weight)))
        self.weight = cast(mpf, mp.fadd(self.weight, weight))

    def accumulate_from_measurements(self, power_measurements: VCCXYPowerMeasurements) -> None:
        """Add the power measurements from the provided `VCCXYPowerMeasurements` class to the stored accumulations.

        Args:
            power_measurements (:obj:`VCCXYPowerMeasurements`): The power measurements to accumulate.
        """
        self.accumulate(
            x_total=power_measurements.x.total,
            x_on=power_measurements.x.nd_on,
            x_off=power_measurements.x.nd_off,
            y_total=power_measurements.y.total,
            y_on=power_measurements.y.nd_on,
            y_off=power_measurements.y.nd_off,
            weight=power_measurements.weight,
        )

    def accumulate_from_other_accumulator(self, other: VCCXYPowerAccumulator) -> None:
        """Add the accumulations from the other provided accumulator to the stored accumulations.

        Args:
            power_measurements (:obj:`VCCXYPowerMeasurements`): The power measurements to accumulate.
        """
        self.x_total = cast(mpf, mp.fadd(self.x_total, other.x_total))
        self.x_on = cast(mpf, mp.fadd(self.x_on, other.x_on))
        self.x_off = cast(mpf, mp.fadd(self.x_off, other.x_off))
        self.y_total = cast(mpf, mp.fadd(self.y_total, other.y_total))
        self.y_on = cast(mpf, mp.fadd(self.y_on, other.y_on))
        self.y_off = cast(mpf, mp.fadd(self.y_off, other.y_off))
        self.weight = cast(mpf, mp.fadd(self.weight, other.weight))

    def average_and_reset(self, convert_to_db: bool = False) -> VCCXYAveragedPowerMeasurements:
        """Compute the average power measurements from the currently stored accumulations and total weight,
        then reset all accumulated values to 0 and return the computed average measurements.

        Args:
            convert_to_db (:obj:`bool`, optional): Whether to convert the final averaged values to dB. Default is False.

        Returns:
            :obj:`VCCXYAveragedPowerMeasurements`: The averaged power measurements.
        """
        resp = VCCXYAveragedPowerMeasurements(
            x=VCCAveragedPowerMeasurement(
                total=self._get_weighted_average(self.x_total, convert_to_db),
                nd_on=self._get_weighted_average(self.x_on, convert_to_db),
                nd_off=self._get_weighted_average(self.x_off, convert_to_db),
            ),
            y=VCCAveragedPowerMeasurement(
                total=self._get_weighted_average(self.y_total, convert_to_db),
                nd_on=self._get_weighted_average(self.y_on, convert_to_db),
                nd_off=self._get_weighted_average(self.y_off, convert_to_db),
            ),
        )
        self.reset()
        return resp

    def reset(self) -> None:
        """Reset all accumulated values to 0."""
        self.x_total = _MPF_ZERO
        self.x_on = _MPF_ZERO
        self.x_off = _MPF_ZERO
        self.y_total = _MPF_ZERO
        self.y_on = _MPF_ZERO
        self.y_off = _MPF_ZERO
        self.weight = _MPF_ZERO

    def _get_weighted_average(self, combined_power: FloatLike, convert_to_db: bool = False) -> FloatLike:
        """Compute and return the weighted average of a single power measurement component."""
        mp.dps = FHS_MPMATH_PRECISION
        if self.weight == 0:
            return _MPF_ZERO
        avg_power = cast(mpf, mp.fdiv(combined_power, self.weight))
        if convert_to_db:
            return power_linear_to_db(avg_power)
        return avg_power
