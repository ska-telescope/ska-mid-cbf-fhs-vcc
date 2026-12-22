from contextlib import AbstractContextManager
from contextlib import nullcontext as does_not_raise
from math import inf, isnan, nan
from typing import Any

import pytest
from ska_mid_cbf_fhs_common import FhsValidationError, MPFloat

from ska_mid_cbf_fhs_vcc.helpers.power_measurement import VCCPowerMeasurement, VCCXYPowerMeasurements


class TestVCCPowerMeasurementDataclasses:
    @pytest.mark.parametrize(
        ("total", "nd_on", "nd_off", "exp_total", "exp_nd_on", "exp_nd_off", "exception_expectation"),
        [
            pytest.param(
                *(0.5, 0.4, 0.3),
                *(MPFloat("0.5"), MPFloat("0.4"), MPFloat("0.3")),
                does_not_raise(),
                id="all_finite_in_range_float_ok",
            ),
            pytest.param(
                *(1, 0, 1),
                *(MPFloat("1.0"), MPFloat("0.0"), MPFloat("1.0")),
                does_not_raise(),
                id="all_finite_in_range_int_ok",
            ),
            pytest.param(
                *(MPFloat("0.5"), MPFloat("0.4"), MPFloat("0.3")),
                *(MPFloat("0.5"), MPFloat("0.4"), MPFloat("0.3")),
                does_not_raise(),
                id="all_finite_in_range_MPFloat_ok",
            ),
            pytest.param(
                *(0.5, nan, 0.3),
                *(MPFloat("0.5"), MPFloat("nan"), MPFloat("0.3")),
                does_not_raise(),
                id="nan_const_ok",
            ),
            pytest.param(
                *(0.5, "NaN", 0.3),
                *(MPFloat("0.5"), MPFloat("nan"), MPFloat("0.3")),
                does_not_raise(),
                id="nan_str_ok",
            ),
            pytest.param(
                *(0.5, inf, 0.3),
                *(None, None, None),
                pytest.raises(FhsValidationError),
                id="inf_const_fail",
            ),
            pytest.param(
                *(0.5, "inf", 0.3),
                *(None, None, None),
                pytest.raises(FhsValidationError),
                id="inf_str_fail",
            ),
            pytest.param(
                *(0.5, -inf, 0.3),
                *(None, None, None),
                pytest.raises(FhsValidationError),
                id="ninf_const_fail",
            ),
            pytest.param(
                *(0.5, "-inf", 0.3),
                *(None, None, None),
                pytest.raises(FhsValidationError),
                id="ninf_str_fail",
            ),
            pytest.param(
                *(MPFloat("1.1"), MPFloat("0.4"), MPFloat("0.3")),
                *(None, None, None),
                pytest.raises(FhsValidationError),
                id="finite_value_too_high_fail",
            ),
            pytest.param(
                *(MPFloat("-0.1"), MPFloat("0.4"), MPFloat("0.3")),
                *(None, None, None),
                pytest.raises(FhsValidationError),
                id="finite_value_too_low_fail",
            ),
        ],
    )
    def test_VCCPowerMeasurement_validation(
        self, total: Any, nd_on: Any, nd_off: Any, exp_total: Any, exp_nd_on: Any, exp_nd_off: Any, exception_expectation: AbstractContextManager
    ):
        with exception_expectation:
            result = VCCPowerMeasurement.from_dict(
                {
                    "total": total,
                    "nd_on": nd_on,
                    "nd_off": nd_off,
                }
            )
            if exp_total is not None:
                assert result.total == exp_total or (isnan(result.total) and isnan(exp_total))
                assert result.nd_on == exp_nd_on or (isnan(result.nd_on) and isnan(exp_nd_on))
                assert result.nd_off == exp_nd_off or (isnan(result.nd_off) and isnan(exp_nd_off))

    @pytest.mark.parametrize(
        ("weight", "exp_weight", "exception_expectation"),
        [
            pytest.param(
                0.5,
                MPFloat("0.5"),
                does_not_raise(),
                id="finite_in_range_float_ok",
            ),
            pytest.param(
                1,
                MPFloat("1.0"),
                does_not_raise(),
                id="finite_in_range_int_ok",
            ),
            pytest.param(
                MPFloat("0.5"),
                MPFloat("0.5"),
                does_not_raise(),
                id="finite_in_range_MPFloat_ok",
            ),
            pytest.param(
                nan,
                MPFloat("0.0"),
                does_not_raise(),
                id="nan_const_ok",
            ),
            pytest.param(
                "NaN",
                MPFloat("0.0"),
                does_not_raise(),
                id="nan_str_ok",
            ),
            pytest.param(
                inf,
                MPFloat("1.0"),
                does_not_raise(),
                id="inf_const_ok",
            ),
            pytest.param(
                "inf",
                MPFloat("1.0"),
                does_not_raise(),
                id="inf_str_ok",
            ),
            pytest.param(
                -inf,
                MPFloat("0.0"),
                does_not_raise(),
                id="ninf_const_ok",
            ),
            pytest.param(
                "-inf",
                MPFloat("0.0"),
                does_not_raise(),
                id="ninf_str_ok",
            ),
        ],
    )
    def test_VCCXYPowerMeasurements_validation(self, weight: Any, exp_weight: Any, exception_expectation: AbstractContextManager):
        with exception_expectation:
            result = VCCXYPowerMeasurements.from_dict(
                {
                    "x": VCCPowerMeasurement(total=0.5, nd_on=0.4, nd_off=0.3),
                    "y": VCCPowerMeasurement(total=0.5, nd_on=0.4, nd_off=0.3),
                    "weight": weight,
                }
            )
            if exp_weight is not None:
                assert result.weight == exp_weight
