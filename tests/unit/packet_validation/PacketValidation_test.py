import pytest

from ska_mid_cbf_fhs_vcc.grpc.vcc_driver_grpc_client import VccDriverGRPCClient
from ska_mid_cbf_fhs_vcc.packet_validation.packet_validation_manager import PacketValidationConfig, PacketValidationManager


class TestPacketValidation:
    @pytest.fixture(scope="function")
    def packet_validation(self):
        """Fixture to set up the Packet Validation block."""
        manager = PacketValidationManager(
            ip_block_id="PacketValidation",
            controlling_device_name="n/a",
            bitstream_path="n/a",
            bitstream_id="n/a",
            bitstream_version="n/a",
            firmware_ip_block_id="n/a",
            firmware_api_class=VccDriverGRPCClient,
            grpc_host="0.0.0.0",
            grpc_port="50051",
            create_log_file=False,
        )
        yield manager

    def test_configure(self, packet_validation: PacketValidationManager):
        """Test the configure method of the VCC Stream Merge block."""
        with open("tests/test_data/ip_block_config/packet_validation.json", "r") as f:
            config_json = f.read()
        result = packet_validation.configure(PacketValidationConfig.from_validated_json(config_json))
        assert result == 0, f"Expected return code 0, got {result}"

    def test_deconfigure(self, packet_validation: PacketValidationManager):
        """Test the deconfigure method of the VCC Stream Merge block."""
        self.test_configure(packet_validation)
        result = packet_validation.deconfigure(None)
        assert result == 0, f"Expected return code 0, got {result}"

    def test_deconfigure_with_argin(self, packet_validation: PacketValidationManager):
        """Test the deconfigure method of the VCC Stream Merge block."""
        self.test_configure(packet_validation)
        with open("tests/test_data/ip_block_config/packet_validation.json", "r") as f:
            config_json = f.read()
        result = packet_validation.deconfigure(PacketValidationConfig.from_validated_json(config_json))
        assert result == 0, f"Expected return code 0, got {result}"

    def test_start(self, packet_validation: PacketValidationManager):
        """Test the start method of the Packet Validation block."""
        result = packet_validation.start().await_result()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_stop(self, packet_validation: PacketValidationManager):
        """Test the stop method of the Packet Validation block."""
        self.test_start(packet_validation)
        result = packet_validation.stop().await_result()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_status(self, packet_validation: PacketValidationManager):
        """Test the status method of the Packet Validation block."""
        packet_validation.status(clear=False)  # implicitly assert no errors raised

    def test_recover(self, packet_validation: PacketValidationManager):
        """Test the recover method of the Packet Validation block."""
        result = packet_validation.recover()
        assert result == 0, f"Expected return code 0, got {result}"
