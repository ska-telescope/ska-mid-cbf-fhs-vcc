from unittest import mock

import pytest

from ska_mid_cbf_fhs_vcc.grpc.vcc_driver_grpc_client import VccDriverGRPCClient
from ska_mid_cbf_fhs_vcc.vcc_stream_merge.vcc_stream_merge_manager import VCCStreamMergeConfigureArgin, VCCStreamMergeManager


class TestVCCStreamMerge:
    @pytest.fixture(scope="function")
    def vcc_stream_merge(self):
        """Fixture to set up the VCC Stream Merge block."""
        manager = VCCStreamMergeManager(
            ip_block_id="VCCStreamMerge",
            controlling_device_name="n/a",
            bitstream_path="n/a",
            bitstream_id="n/a",
            bitstream_version="n/a",
            firmware_ip_block_id="n/a",
            create_log_file=False,
            firmware_api_class=VccDriverGRPCClient,
            grpc_host="0.0.0.0",
            grpc_port="50051",
        )
        yield manager

    def test_configure(self, vcc_stream_merge: VCCStreamMergeManager):
        """Test the configure method of the VCC Stream Merge block."""
        with open("tests/test_data/ip_block_config/vcc_stream_merge.json", "r") as f:
            config_json = f.read()
        result = vcc_stream_merge.configure(VCCStreamMergeConfigureArgin.from_validated_json(config_json))
        assert result == 0, f"Expected return code 0, got {result}"

    def test_configure_failed(self, vcc_stream_merge: VCCStreamMergeManager):
        """Test the configure method of the VCC Stream Merge block."""
        with open("tests/test_data/ip_block_config/vcc_stream_merge.json", "r") as f:
            config_json = f.read()
        with mock.patch("ska_mid_cbf_fhs_common.BaseIPBlockManager.configure", return_value=1):
            result = vcc_stream_merge.configure(VCCStreamMergeConfigureArgin.from_validated_json(config_json))
            assert result == 1, f"Expected return code 1, got {result}"

    def test_deconfigure(self, vcc_stream_merge: VCCStreamMergeManager):
        """Test the deconfigure method of the VCC Stream Merge block."""
        self.test_configure(vcc_stream_merge)
        result = vcc_stream_merge.deconfigure()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_deconfigure_with_argin(self, vcc_stream_merge: VCCStreamMergeManager):
        """Test the deconfigure method of the VCC Stream Merge block."""
        self.test_configure(vcc_stream_merge)
        with open("tests/test_data/ip_block_config/vcc_stream_merge.json", "r") as f:
            config_json = f.read()
        result = vcc_stream_merge.deconfigure(VCCStreamMergeConfigureArgin.from_validated_json(config_json))
        assert result == 0, f"Expected return code 0, got {result}"

    def test_deconfigure_failed(self, vcc_stream_merge: VCCStreamMergeManager):
        """Test the deconfigure method of the VCC Stream Merge block."""
        with open("tests/test_data/ip_block_config/vcc_stream_merge.json", "r") as f:
            config_json = f.read()
        with mock.patch("ska_mid_cbf_fhs_common.BaseIPBlockManager.deconfigure", return_value=1):
            result = vcc_stream_merge.deconfigure(VCCStreamMergeConfigureArgin.from_validated_json(config_json))
            assert result == 1, f"Expected return code 1, got {result}"

    def test_start(self, vcc_stream_merge: VCCStreamMergeManager):
        """Test the start method of the VCC Stream Merge block."""
        result = vcc_stream_merge.start()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_stop(self, vcc_stream_merge: VCCStreamMergeManager):
        """Test the stop method of the VCC Stream Merge block."""
        self.test_start(vcc_stream_merge)
        result = vcc_stream_merge.stop()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_status(self, vcc_stream_merge: VCCStreamMergeManager):
        """Test the status method of the VCC Stream Merge block."""
        vcc_stream_merge.status(clear=False)  # implicitly assert no errors raised

    def test_recover(self, vcc_stream_merge: VCCStreamMergeManager):
        """Test the recover method of the VCC Stream Merge block."""
        result = vcc_stream_merge.recover()
        assert result == 0, f"Expected return code 0, got {result}"
