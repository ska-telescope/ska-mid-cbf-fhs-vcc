import logging
from concurrent import futures

import grpc
import pytest
from ska_mid_cbf_fhs_vcc_grpc_controller.driver_registry.driver_registry_base import DriverInfo
from ska_mid_cbf_fhs_vcc_grpc_controller.driver_registry.vcc_driver_registry import VccDriverRegistry
from ska_mid_cbf_fhs_vcc_grpc_controller.generated.vcc_drivers import (
    vcc_drivers_pb2_grpc,
)
from ska_mid_cbf_fhs_vcc_grpc_controller.services.vcc_driver_servicer import VccDriverServicer
from ska_mid_cbf_fhs_vcc_grpc_controller.simulators.vcc_mock_driver_instantiator import MockDriver, VccMockDriverInstantiator

from ska_mid_cbf_fhs_vcc.grpc.vcc_driver_grpc_client import VccDriverGRPCClient

card = "t1413c1"


@pytest.fixture
def grpc_setup(logger: logging.Logger):
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=2))
    driver_registry = VccDriverRegistry(logger)

    mock_driver_instantiator = VccMockDriverInstantiator(driver_registry)
    mock_driver_instantiator.instantiate_mock_drivers("t1413c1")

    vcc_drivers_servicer = VccDriverServicer(logger, driver_registry)
    vcc_drivers_pb2_grpc.add_VccFpgaDriverServicer_to_server(vcc_drivers_servicer, server)

    port = server.add_insecure_port("localhost:0")
    server.start()

    yield (port, driver_registry)

    server.stop(None)


class TestVccDriverGRPCClient:
    def test_sys_id_configure(self, grpc_setup: tuple[str, VccDriverRegistry], logger: logging.Logger):
        vcc_grpc_client = VccDriverGRPCClient("card0_sys_id_base_driver", logger, "localhost", grpc_setup[0])
        sys_id_config = {
            "scratch": 10,
        }

        driver_info: DriverInfo | None = grpc_setup[1].get_driver_info_obj("card0_sys_id_base_driver")
        assert driver_info is not None
        assert isinstance(driver_info.driver, MockDriver)

        vcc_grpc_client.configure(sys_id_config)

        assert driver_info.driver.configuration["scratch"] == 10

    def test_wideband_input_buffer_configure(self, grpc_setup: tuple[str, VccDriverRegistry], logger: logging.Logger):
        vcc_grpc_client = VccDriverGRPCClient(f"{card}_receptor0_wideband_input_buffer_driver", logger, "localhost", grpc_setup[0])
        wib_config = {
            "expected_sample_rate": int(3.96e9),
            "noise_diode_transition_holdoff_seconds": 0.0,
            "expected_dish_band": 1,
        }

        driver_info: DriverInfo | None = grpc_setup[1].get_driver_info_obj(f"{card}_receptor0_wideband_input_buffer_driver")
        assert driver_info is not None
        assert isinstance(driver_info.driver, MockDriver)

        vcc_grpc_client.configure(wib_config)

        expected_config = {
            "expected_sample_rate": int(3.96e9),
            "noise_diode_transition_holdoff_seconds": 0.0,
            "expected_dish_band": 1,
        }

        assert driver_info.driver.configuration == expected_config

    def test_wideband_input_buffer_deconfigure_with_config(self, grpc_setup: tuple[str, VccDriverRegistry], logger: logging.Logger):
        self.test_wideband_input_buffer_configure(grpc_setup, logger)

        vcc_grpc_client = VccDriverGRPCClient(f"{card}_receptor0_wideband_input_buffer_driver", logger, "localhost", grpc_setup[0])
        wib_config = {
            "expected_sample_rate": int(3.96e9),
            "noise_diode_transition_holdoff_seconds": 0.0,
            "expected_dish_band": 1,
        }

        driver_info: DriverInfo | None = grpc_setup[1].get_driver_info_obj(f"{card}_receptor0_wideband_input_buffer_driver")
        assert driver_info is not None
        assert isinstance(driver_info.driver, MockDriver)

        vcc_grpc_client.deconfigure(wib_config)

        assert driver_info.driver.configuration == {}

    def test_wideband_input_buffer_deconfigure_without_config(self, grpc_setup: tuple[str, VccDriverRegistry], logger: logging.Logger):
        self.test_wideband_input_buffer_configure(grpc_setup, logger)

        vcc_grpc_client = VccDriverGRPCClient(f"{card}_receptor0_wideband_input_buffer_driver", logger, "localhost", grpc_setup[0])

        driver_info: DriverInfo | None = grpc_setup[1].get_driver_info_obj(f"{card}_receptor0_wideband_input_buffer_driver")
        assert driver_info is not None
        assert isinstance(driver_info.driver, MockDriver)

        vcc_grpc_client.deconfigure()

        assert driver_info.driver.configuration == {}

    def test_b123_vcc_osppfb_channeliser_configure(self, grpc_setup: tuple[str, VccDriverRegistry], logger: logging.Logger):
        vcc_grpc_client = VccDriverGRPCClient(f"{card}_receptor0_band123_vcc_driver", logger, "localhost", grpc_setup[0])
        vcc_config = {
            "sample_rate": 0,
            "pol": 0,
            "channel": 0,
            "gain": 0.0,
        }

        driver_info: DriverInfo | None = grpc_setup[1].get_driver_info_obj(f"{card}_receptor0_band123_vcc_driver")
        assert driver_info is not None
        assert isinstance(driver_info.driver, MockDriver)

        vcc_grpc_client.configure(vcc_config)

        expected_config = {
            "sample_rate": 0,
            "pol": 0,
            "channel": 0,
            "gain": 0.0,
        }

        assert driver_info.driver.configuration == expected_config

    def test_b123_vcc_osppfb_channeliser_deconfigure_with_config(self, grpc_setup: tuple[str, VccDriverRegistry], logger: logging.Logger):
        self.test_wideband_input_buffer_configure(grpc_setup, logger)

        vcc_grpc_client = VccDriverGRPCClient(f"{card}_receptor0_band123_vcc_driver", logger, "localhost", grpc_setup[0])
        vcc_config = {
            "sample_rate": 0,
            "pol": 0,
            "channel": 0,
            "gain": 0.0,
        }

        driver_info: DriverInfo | None = grpc_setup[1].get_driver_info_obj(f"{card}_receptor0_band123_vcc_driver")
        assert driver_info is not None
        assert isinstance(driver_info.driver, MockDriver)

        vcc_grpc_client.deconfigure(vcc_config)

        assert driver_info.driver.configuration == {}
