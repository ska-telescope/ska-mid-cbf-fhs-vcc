import pytest

from ska_mid_cbf_fhs_vcc.grpc.vcc_driver_grpc_client import VccDriverGRPCClient
from ska_mid_cbf_fhs_vcc.wideband_frequency_shifter.wideband_frequency_shifter_manager import WidebandFrequencyShifterConfig, WidebandFrequencyShifterManager


class TestWidebandFrequencyShifter:
    @pytest.fixture(scope="function")
    def wideband_frequency_shifter(self):
        """Fixture to set up the Wideband Frequency Shifter."""
        manager = WidebandFrequencyShifterManager(
            ip_block_id="WidebandFrequencyShifter",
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

    def test_configure(self, wideband_frequency_shifter: WidebandFrequencyShifterManager):
        """Test the configure method of the Wideband Frequency Shifter."""
        with open("tests/test_data/ip_block_config/wideband_frequency_shifter.json", "r") as f:
            config_json = f.read()
        result = wideband_frequency_shifter.configure(WidebandFrequencyShifterConfig.from_validated_json(config_json))
        assert result == 0, f"Expected return code 0, got {result}"

    def test_deconfigure(self, wideband_frequency_shifter: WidebandFrequencyShifterManager):
        """Test the deconfigure method of the Wideband Frequency Shifter."""
        self.test_configure(wideband_frequency_shifter)
        result = wideband_frequency_shifter.deconfigure()
        assert result == 0, f"Expected return code 0, got {result}"

    def test_deconfigure_with_argin(self, wideband_frequency_shifter: WidebandFrequencyShifterManager):
        """Test the deconfigure method of the Wideband Frequency Shifter."""
        self.test_configure(wideband_frequency_shifter)
        with open("tests/test_data/ip_block_config/wideband_frequency_shifter.json", "r") as f:
            config_json = f.read()
        result = wideband_frequency_shifter.deconfigure(WidebandFrequencyShifterConfig.from_validated_json(config_json))
        assert result == 0, f"Expected return code 0, got {result}"

    def test_status(self, wideband_frequency_shifter: WidebandFrequencyShifterManager):
        """Test the status method of the Wideband Frequency Shifter."""
        wideband_frequency_shifter.status(clear=False)  # implicitly assert no errors raised

    def test_recover(self, wideband_frequency_shifter: WidebandFrequencyShifterManager):
        """Test the recover method of the Wideband Frequency Shifter."""
        result = wideband_frequency_shifter.recover()
        assert result == 0, f"Expected return code 0, got {result}"
