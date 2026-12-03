import logging
from concurrent import futures
from unittest import mock

import grpc
import pytest
from ska_mid_cbf_fhs_vcc_grpc_controller.driver_registry.vcc_driver_registry import VccDriverRegistry
from ska_mid_cbf_fhs_vcc_grpc_controller.generated.vcc_drivers import (
    vcc_drivers_pb2_grpc,
)
from ska_mid_cbf_fhs_vcc_grpc_controller.services.vcc_driver_servicer import VccDriverServicer
from ska_mid_cbf_fhs_vcc_grpc_controller.simulators.vcc_mock_driver_instantiator import VccMockDriverInstantiator

from ska_mid_cbf_fhs_vcc.grpc.vcc_controller_grpc_client import VccControllerGRPCClient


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


@pytest.fixture
def ctrl_grpc_client(grpc_setup: tuple[str, VccDriverRegistry], logger: logging.Logger):
    return VccControllerGRPCClient(logger, "t1413c1", 1, "localhost", grpc_setup[0])


class TestVccControllerGRPCClient:
    def test_read_power_band1(self, ctrl_grpc_client: VccControllerGRPCClient):
        resp = ctrl_grpc_client.read_power(band=1)

        assert resp is not None
        assert resp.timestamp >= 0
        assert resp.b123.x.total is not None
        assert resp.fs.get(11) is not None

    def test_read_power_band5(self, ctrl_grpc_client: VccControllerGRPCClient):
        resp = ctrl_grpc_client.read_power(band=5)

        assert resp is not None
        assert resp.timestamp >= 0
        assert resp.b5b.x.total is not None
        assert resp.fs.get(21) is not None

    def test_read_power_failed_rpc_error(self, ctrl_grpc_client: VccControllerGRPCClient):
        with mock.patch("ska_mid_cbf_fhs_vcc.grpc.vcc_controller_grpc_client.MessageToDict", side_effect=grpc.RpcError("mock_grpc_exc")):
            resp = ctrl_grpc_client.read_power(band=1)
            assert resp is None

    def test_read_power_failed_got_none(self, ctrl_grpc_client: VccControllerGRPCClient):
        with (
            mock.patch("ska_mid_cbf_fhs_vcc.grpc.vcc_controller_grpc_client.VccControllerGRPCClient.send_request", return_value=None),
            pytest.raises(RuntimeError),
        ):
            ctrl_grpc_client.read_power(band=1)
