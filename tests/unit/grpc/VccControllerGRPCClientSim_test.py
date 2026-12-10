import logging

import pytest

from ska_mid_cbf_fhs_vcc.grpc.vcc_controller_grpc_client_sim import VccControllerGRPCClientSim


@pytest.fixture
def ctrl_grpc_client_sim(logger: logging.Logger):
    return VccControllerGRPCClientSim(logger)


class TestVccControllerGRPCClientSim:
    def test_read_power_band1(self, ctrl_grpc_client_sim: VccControllerGRPCClientSim):
        resp = ctrl_grpc_client_sim.read_power(band=1)

        assert resp is not None
        assert resp.timestamp >= 0
        assert resp.b123.x.total is not None
        assert resp.fs.get(11) is not None

    def test_read_power_band5(self, ctrl_grpc_client_sim: VccControllerGRPCClientSim):
        resp = ctrl_grpc_client_sim.read_power(band=5)

        assert resp is not None
        assert resp.timestamp >= 0
        assert resp.b5b.x.total is not None
        assert resp.fs.get(21) is not None

    def test_read_power_failed_unsupported_band(self, ctrl_grpc_client_sim: VccControllerGRPCClientSim):
        resp = ctrl_grpc_client_sim.read_power(band=3)
        assert resp is None

    def test_read_power_failed_invalid_band(self, ctrl_grpc_client_sim: VccControllerGRPCClientSim):
        resp = ctrl_grpc_client_sim.read_power(band=777)
        assert resp is None
