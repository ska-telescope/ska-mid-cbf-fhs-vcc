import logging
from collections.abc import Iterable
from typing import Any
from unittest import mock

import pytest
from ska_control_model import SimulationMode

from ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_dataclasses import VCCAllBandsConfigureVCCBiteArgin
from ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_manager import VCCBiteManager, VCCBitePacketErrorInjectorStimulus
from ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_simulator import VCCBiteManagerSimulator


class TestVCCBiteManager:
    @pytest.fixture(scope="function")
    def vcc_bite_manager(self, logger: logging.Logger):
        """Fixture to set up the VCC BITE Manager."""
        manager = VCCBiteManager(
            logger=logger,
            grpc_host="0.0.0.0",
            grpc_port="50051",
            simulation_mode=SimulationMode.TRUE,
        )
        yield manager

    def run_configure(self, vcc_bite_manager: VCCBiteManager, config_file_path="tests/test_data/command_inputs/configure_vcc_bite.json") -> int:
        with open(config_file_path, "r") as f:
            config_json = f.read()
        return vcc_bite_manager.configure(VCCAllBandsConfigureVCCBiteArgin.from_validated_json(config_json))

    def test_init_fw_mode_ok(self, logger: logging.Logger):
        with mock.patch("ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_manager.VccDriverGRPCClient"):
            _ = VCCBiteManager(
                logger=logger,
                grpc_host="0.0.0.0",
                grpc_port="50051",
                simulation_mode=SimulationMode.FALSE,
            )

    def test_configure(self, vcc_bite_manager: VCCBiteManager):
        """Test the configure method of the VCC BITE Manager."""
        result = self.run_configure(vcc_bite_manager)
        assert result == 0, f"Expected return code 0, got {result}"

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("VCCSourceSelectSimulator", [1]),
            ("VCCBiteControlSimulator", [1]),
            ("VCCBiteToneGenSimulator", [1]),
            ("VCCBiteGaussianNoiseGeneratorSimulator", [1]),
            ("VCCBiteGaussianNoiseGeneratorSimulator", [0, 1]),
            ("VCCBiteNoiseDiodeSimulator", [1]),
            ("VCCBiteNoiseDiodeSimulator", [0, 1]),
            ("VCCBitePolarizationCouplerSimulator", [1]),
            ("VCCBiteSPFRxPacketizerSimulator", [1]),
        ],
    )
    def test_configure_ip_block_configure_failed(
        self,
        patch_class: str,
        side_effect: Iterable[Any],
        vcc_bite_manager: VCCBiteManager,
    ):
        with mock.patch(
            f"ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_simulator.{patch_class}.configure",
            side_effect=side_effect,
        ):
            result = self.run_configure(vcc_bite_manager)
            assert result == 1, f"Expected return code 1, got {result}"

    def test_deconfigure(self, vcc_bite_manager: VCCBiteManager):
        """Test the deconfigure method of the VCC BITE Manager."""
        self.test_configure(vcc_bite_manager)
        result = vcc_bite_manager.deconfigure()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_deconfigure_stop_failed(self, vcc_bite_manager: VCCBiteManager):
        """Test the deconfigure method of the VCC BITE Manager."""
        self.test_configure(vcc_bite_manager)
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_manager.VCCBiteManager.stop",
            return_value=1,
        ):
            result = vcc_bite_manager.deconfigure()
            assert result == 1, f"Expected return code 1, got {result}"

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("VCCSourceSelectSimulator", [1]),
            ("VCCBiteControlSimulator", [1]),
            # ("VCCBiteToneGenSimulator", [1]),  TODO: uncomment when driver deconfigure() fixed
            ("VCCBiteGaussianNoiseGeneratorSimulator", [1]),
            ("VCCBiteGaussianNoiseGeneratorSimulator", [0, 1]),
            ("VCCBiteNoiseDiodeSimulator", [1]),
            ("VCCBiteNoiseDiodeSimulator", [0, 1]),
            ("VCCBitePolarizationCouplerSimulator", [1]),
            # ("VCCBiteSPFRxPacketizerSimulator", [1]),  TODO: uncomment when driver deconfigure() fixed
        ],
    )
    def test_deconfigure_ip_block_deconfigure_failed(
        self,
        patch_class: str,
        side_effect: Iterable[Any],
        vcc_bite_manager: VCCBiteManager,
    ):
        with mock.patch(
            f"ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_simulator.{patch_class}.deconfigure",
            side_effect=side_effect,
        ):
            result = vcc_bite_manager.deconfigure()
            assert result == 1, f"Expected return code 1, got {result}"

    def test_start(self, vcc_bite_manager: VCCBiteManager):
        """Test the start method of the VCC BITE Manager."""
        result = vcc_bite_manager.start()
        assert result == 0, f"Expected return code 0, got {result}"

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("VCCSourceSelectSimulator", [1]),
            ("VCCBiteControlSimulator", [1]),
            ("VCCBiteToneGenSimulator", [1]),
            ("VCCBiteGaussianNoiseGeneratorSimulator", [1]),
            ("VCCBiteGaussianNoiseGeneratorSimulator", [0, 1]),
            ("VCCBiteNoiseDiodeSimulator", [1]),
            ("VCCBiteNoiseDiodeSimulator", [0, 1]),
            ("VCCBitePolarizationCouplerSimulator", [1]),
            ("VCCBiteSPFRxPacketizerSimulator", [1]),
        ],
    )
    def test_start_ip_block_start_failed(
        self,
        patch_class: str,
        side_effect: Iterable[Any],
        vcc_bite_manager: VCCBiteManager,
    ):
        with mock.patch(
            f"ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_simulator.{patch_class}.start",
            side_effect=side_effect,
        ):
            result = vcc_bite_manager.start()
            assert result == 1, f"Expected return code 1, got {result}"

    def test_stop(self, vcc_bite_manager: VCCBiteManager):
        """Test the stop method of the VCC BITE Manager."""
        self.test_start(vcc_bite_manager)
        result = vcc_bite_manager.stop()
        assert result == 0, f"Expected return code 0, got {result}"

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("VCCSourceSelectSimulator", [1]),
            ("VCCBiteControlSimulator", [1]),
            ("VCCBiteToneGenSimulator", [1]),
            ("VCCBiteGaussianNoiseGeneratorSimulator", [1]),
            ("VCCBiteGaussianNoiseGeneratorSimulator", [0, 1]),
            ("VCCBiteNoiseDiodeSimulator", [1]),
            ("VCCBiteNoiseDiodeSimulator", [0, 1]),
            ("VCCBitePolarizationCouplerSimulator", [1]),
            ("VCCBiteSPFRxPacketizerSimulator", [1]),
        ],
    )
    def test_stop_ip_block_stop_failed(
        self,
        patch_class: str,
        side_effect: Iterable[Any],
        vcc_bite_manager: VCCBiteManager,
    ):
        with mock.patch(
            f"ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_simulator.{patch_class}.stop",
            side_effect=side_effect,
        ):
            result = vcc_bite_manager.stop()
            assert result == 1, f"Expected return code 1, got {result}"

    def test_status(self, vcc_bite_manager: VCCBiteManager):
        """Test the status method of the VCC BITE Manager."""
        result = vcc_bite_manager.status(clear=False)
        assert result is not None, f"Expected valid return value, got {result}"

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("VCCSourceSelectSimulator", [None]),
            ("VCCBiteControlSimulator", [None]),
            ("VCCBiteToneGenSimulator", [None]),
            ("VCCBiteGaussianNoiseGeneratorSimulator", [None]),
            ("VCCBiteGaussianNoiseGeneratorSimulator", [{"seed": 0, "mean": 1, "std_dev": 1}, None]),
            ("VCCBiteNoiseDiodeSimulator", [None]),
            ("VCCBiteNoiseDiodeSimulator", [{"sample_rate": 0, "switching_period": 1.0, "seed": 0, "std_dev": 1.0}, None]),
            ("VCCBitePolarizationCouplerSimulator", [None]),
            ("VCCBiteSPFRxPacketizerSimulator", [None]),
        ],
    )
    def test_status_ip_block_status_failed(
        self,
        patch_class: str,
        side_effect: Iterable[Any],
        vcc_bite_manager: VCCBiteManager,
    ):
        with mock.patch(
            f"ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_simulator.{patch_class}.status",
            side_effect=side_effect,
        ):
            result = vcc_bite_manager.status()
            assert result is None, f"Expected result `None`, got {result}"

    def test_manager_simulator_status(self, logger: logging.Logger):
        """Test the status method of the VCC BITE Manager Simulator."""
        sim = VCCBiteManagerSimulator("asdf", logger)
        result = sim.status(clear=False)
        assert result is not None, f"Expected valid return value, got {result}"

    def test_stimulate_packet_error_injector_ok(self, vcc_bite_manager: VCCBiteManager):
        result = vcc_bite_manager.stimulate_packet_error_injector(
            VCCBitePacketErrorInjectorStimulus(
                error_count=16,
                inject_flag_err=True,
            )
        )
        assert result == 0, f"Expected return code 0, got {result}"

    def test_stimulate_packet_error_injector_failed(self, vcc_bite_manager: VCCBiteManager):
        with mock.patch(
            "ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_simulator.VCCBitePacketErrorInjectorSimulator.configure",
            return_value=1,
            create=True,
        ):
            result = vcc_bite_manager.stimulate_packet_error_injector(
                VCCBitePacketErrorInjectorStimulus(
                    error_count=16,
                    inject_flag_err=True,
                )
            )
            assert result == 1, f"Expected return code 1, got {result}"
