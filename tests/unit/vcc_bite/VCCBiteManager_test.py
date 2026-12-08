import logging
from collections.abc import Iterable
from typing import Any
from unittest import mock

import pytest
from ska_control_model import SimulationMode

from ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_dataclasses import VCCAllBandsConfigureVCCBiteArgin
from ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_manager import VCCBiteManager
from ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_simulator import VCCBiteManagerSimulator


class TestVCCBiteManager:
    @pytest.fixture(scope="function")
    def vcc_bite_manager(self, logger: logging.Logger):
        """Fixture to set up the VCC Bite Manager."""
        manager = VCCBiteManager(
            logger=logger,
            grpc_host="0.0.0.0",
            grpc_port="50051",
            simulation_mode=SimulationMode.TRUE,
        )
        yield manager

    # TODO: Uncomment fixture when firmware mode is working
    # @pytest.fixture(scope="function")
    # def vcc_bite_firmware(self, logger: logging.Logger):
    #     """Fixture to set up the VCC Bite."""

    #     server = grpc.server(
    #         futures.ThreadPoolExecutor(max_workers=2),
    #     )

    #     driver_registry = DriverRegistry(logger)
    #     mock_driver_instantiator = MockDriverInstantiator(driver_registry, "")
    #     mock_driver_instantiator.instantiate_mock_drivers()
    #     vcc_drivers_servicer = VccDriverServicer(logger, driver_registry)

    #     vcc_drivers_pb2_grpc.add_VccFpgaDriverServicer_to_server(vcc_drivers_servicer, server)

    #     server.add_insecure_port("localhost:50051")
    #     server.start()

    #     manager = VCCBiteManager(
    #         logger=logger,
    #         simulation_mode=SimulationMode.FALSE,
    #     )
    #     yield manager

    #     server.stop(None)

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
        """Test the configure method of the VCC Bite."""
        result = self.run_configure(vcc_bite_manager)
        assert result == 0, f"Expected return code 0, got {result}"

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("VCCSourceSelectSimulator", [1]),
            ("VCCBiteSimulator", [1]),
            ("VCCBiteToneGenSimulator", [1]),
            ("GaussianNoiseDriverSimulator", [1]),
            ("GaussianNoiseDriverSimulator", [0, 1]),
            ("NoiseDiodeSimulator", [1]),
            ("NoiseDiodeSimulator", [0, 1]),
            ("PolarizationCouplerSimulator", [1]),
            ("SPFRxPacketizerSimulator", [1]),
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
        """Test the deconfigure method of the VCC Bite."""
        self.test_configure(vcc_bite_manager)
        result = vcc_bite_manager.deconfigure()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_deconfigure_stop_failed(self, vcc_bite_manager: VCCBiteManager):
        """Test the deconfigure method of the VCC Bite."""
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
            ("VCCBiteSimulator", [1]),
            # ("VCCBiteToneGenSimulator", [1]),  TODO: uncomment when driver deconfigure() fixed
            ("GaussianNoiseDriverSimulator", [1]),
            ("GaussianNoiseDriverSimulator", [0, 1]),
            ("NoiseDiodeSimulator", [1]),
            ("NoiseDiodeSimulator", [0, 1]),
            ("PolarizationCouplerSimulator", [1]),
            # ("SPFRxPacketizerSimulator", [1]),  TODO: uncomment when driver deconfigure() fixed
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
        """Test the start method of the VCC Bite."""
        result = vcc_bite_manager.start()
        assert result == 0, f"Expected return code 0, got {result}"

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("VCCSourceSelectSimulator", [1]),
            ("VCCBiteSimulator", [1]),
            ("VCCBiteToneGenSimulator", [1]),
            ("GaussianNoiseDriverSimulator", [1]),
            ("GaussianNoiseDriverSimulator", [0, 1]),
            ("NoiseDiodeSimulator", [1]),
            ("NoiseDiodeSimulator", [0, 1]),
            ("PolarizationCouplerSimulator", [1]),
            ("SPFRxPacketizerSimulator", [1]),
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
        """Test the stop method of the VCC Bite."""
        self.test_start(vcc_bite_manager)
        result = vcc_bite_manager.stop()
        assert result == 0, f"Expected return code 0, got {result}"

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("VCCSourceSelectSimulator", [1]),
            ("VCCBiteSimulator", [1]),
            ("VCCBiteToneGenSimulator", [1]),
            ("GaussianNoiseDriverSimulator", [1]),
            ("GaussianNoiseDriverSimulator", [0, 1]),
            ("NoiseDiodeSimulator", [1]),
            ("NoiseDiodeSimulator", [0, 1]),
            ("PolarizationCouplerSimulator", [1]),
            ("SPFRxPacketizerSimulator", [1]),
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
        """Test the status method of the VCC Bite."""
        result = vcc_bite_manager.status(clear=False)
        assert result is not None, f"Expected valid return value, got {result}"

    @pytest.mark.parametrize(
        ("patch_class", "side_effect"),
        [
            ("VCCSourceSelectSimulator", [None]),
            ("VCCBiteSimulator", [None]),
            ("VCCBiteToneGenSimulator", [None]),
            ("GaussianNoiseDriverSimulator", [None]),
            ("GaussianNoiseDriverSimulator", [{"seed": 0, "mean": 1, "std_dev": 1}, None]),
            ("NoiseDiodeSimulator", [None]),
            ("NoiseDiodeSimulator", [{"sample_rate": 0, "switching_period": 1.0, "seed": 0, "std_dev": 1.0}, None]),
            ("PolarizationCouplerSimulator", [None]),
            ("SPFRxPacketizerSimulator", [None]),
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
        """Test the status method of the VCC Bite Manager Simulator."""
        sim = VCCBiteManagerSimulator("asdf", logger)
        result = sim.status(clear=False)
        assert result is not None, f"Expected valid return value, got {result}"

    # TODO: Uncomment tests when firmware mode is working
    # def test_configure_firmware(self, vcc_bite_firmware: VCCBiteManager):
    #     """Test the configure method of the VCC Bite."""
    #     with open("tests/test_data/command_inputs/configure_vcc_bite.json", "r") as f:
    #         config_json = f.read()
    #     result = vcc_bite_firmware.configure(VCCAllBandsConfigureVCCBiteArgin.from_validated_json(config_json))
    #     assert result == 0, f"Expected return code 0, got {result}"

    # def test_deconfigure_firmware(self, vcc_bite_firmware: VCCBiteManager):
    #     """Test the deconfigure method of the VCC Bite."""
    #     self.test_configure(vcc_bite_firmware)
    #     result = vcc_bite_firmware.deconfigure()
    #     assert result == 0, f"Expected return code 0, got {result}"

    # def test_start_firmware(self, vcc_bite_firmware: VCCBiteManager):
    #     """Test the start method of the VCC Bite."""
    #     result = vcc_bite_firmware.start()
    #     assert result == 0, f"Expected return code 0, got {result}"

    # def test_stop_firmware(self, vcc_bite_firmware: VCCBiteManager):
    #     """Test the stop method of the VCC Bite."""
    #     self.test_start(vcc_bite_firmware)
    #     result = vcc_bite_firmware.stop()
    #     assert result == 0, f"Expected return code 0, got {result}"

    # def test_status_firmware(self, vcc_bite_firmware: VCCBiteManager):
    #     """Test the status method of the VCC Bite."""
    #     result = vcc_bite_firmware.status(clear=False)
    #     assert result is not None, f"Expected valid return value, got {result}"
