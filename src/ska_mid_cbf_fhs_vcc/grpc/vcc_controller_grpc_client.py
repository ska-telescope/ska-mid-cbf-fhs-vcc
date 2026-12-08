from __future__ import annotations

import logging
from enum import Enum

import grpc
from google.protobuf.json_format import MessageToDict
from ska_mid_cbf_fhs_common.grpc.client.grpc_client import GRPCClient, GRPCInfo
from ska_mid_cbf_fhs_vcc_grpc_controller.generated.vcc_drivers import vcc_drivers_pb2, vcc_drivers_pb2_grpc

from ska_mid_cbf_fhs_vcc.grpc.vcc_controller_grpc_client_protocol import VccControllerGRPCClientProtocol
from ska_mid_cbf_fhs_vcc.helpers.power_measurement import VCCPowerMeasurementResponse


class MessageClassParts(Enum):
    PB2_CLASS = 0
    PB2_MODULE_OBJ = 1


class VccControllerGRPCClient(GRPCClient, VccControllerGRPCClientProtocol):
    def __init__(self, logger: logging.Logger, card: str, receptor_idx: int, host: str = "0.0.0.0", port: str = "50051") -> None:
        self.card = card
        self.receptor_idx = receptor_idx
        grpc_info: GRPCInfo = GRPCInfo(
            pb2_class=vcc_drivers_pb2,
            pb2_grpc_class=vcc_drivers_pb2_grpc,
            pb2_grpc_stub_class=vcc_drivers_pb2_grpc.VccFpgaDriverStub,
            host=host,
            port=port,
        )
        GRPCClient.__init__(self, logger, grpc_info)

    def read_power(self, band: int) -> VCCPowerMeasurementResponse | None:
        """Retrieve and return power measurements from all WB and FS power meters."""
        try:
            resp: vcc_drivers_pb2.ReadPowerReply | None = self.send_request(
                "read_power",
                vcc_drivers_pb2.ReadPowerRequest(card=self.card, receptor_idx=self.receptor_idx, band=band),
            )
            if resp is None:
                self.logger.error("Got None as response to read_power call")
                return None

            resp_dict = MessageToDict(resp, preserving_proto_field_name=True)
            self.logger.debug(f"[ReadPowerReply] resp_dict={resp_dict}")
            resp_dc = VCCPowerMeasurementResponse.from_dict(resp_dict)

            return resp_dc
        except grpc.RpcError as rpc_ex:
            self.logger.error(f"read_power() failed unexpectedly: {rpc_ex!r}")
            return None
