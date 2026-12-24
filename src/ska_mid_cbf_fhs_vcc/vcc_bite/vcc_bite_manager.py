import logging
from enum import IntEnum
from typing import Annotated

from pydantic import Field
from ska_control_model import SimulationMode
from ska_mid_cbf_fhs_common import FhsDataclass, UInt32, UInt64, convert_dish_id_str_to_uint16

from ska_mid_cbf_fhs_vcc.grpc.vcc_driver_grpc_client import VccDriverGRPCClient
from ska_mid_cbf_fhs_vcc.vcc_all_bands.vcc_all_bands_dataclasses import VCCAllBandsConfigureVCCBiteArgin, VCCAllBandsDeconfigureVCCBiteArgin
from ska_mid_cbf_fhs_vcc.vcc_bite.vcc_bite_simulator import (
    VCCBiteControlSimulator,
    VCCBiteGaussianNoiseGeneratorSimulator,
    VCCBiteNoiseDiodeSimulator,
    VCCBitePacketErrorInjectorSimulator,
    VCCBitePolarizationCouplerSimulator,
    VCCBiteSPFRxPacketizerSimulator,
    VCCBiteToneGenSimulator,
    VCCSourceSelectSimulator,
)


class VCCDataSource(IntEnum):
    ETHERNET_200GB = 0
    VCC_BITE = 1
    ARKVILLE_PCIE = 2
    RESERVED = 3


class VCCSourceSelectConfig(FhsDataclass):
    source_select: VCCDataSource
    test_select: bool


class VCCBiteControlConfig(FhsDataclass):
    band: Annotated[UInt32, Field(ge=1, le=5)] = 1
    start_time: UInt32 = 0
    sample_rate: UInt64 = 3_960_000_000
    speed: Annotated[float, Field(ge=0.0, le=1.5)] = 1


class VCCBiteToneGenConfig(FhsDataclass):
    sample_rate: UInt64
    frequency: float
    magnitude: Annotated[float, Field(ge=0.0, le=1.0)]
    band: Annotated[UInt32, Field(ge=1, le=5)]


class VCCBiteGaussianNoiseGeneratorConfig(FhsDataclass):
    seed: UInt32
    mean: Annotated[float, Field(ge=-1.0, le=1.0)]
    std_dev: float


class VCCBiteNoiseDiodeConfig(FhsDataclass):
    sample_rate: UInt64
    switching_period: float
    seed: UInt32
    std_dev: float


class VCCBitePolarizationCouplerConfig(FhsDataclass):
    correlation_coefficient: Annotated[float, Field(ge=-1.0, le=1.0)]
    delay_enable: bool


class VCCBiteSPFRxPacketizerConfig(FhsDataclass):
    local_mac: UInt64
    remote_mac: UInt64
    ethertype: UInt64
    dish_id: UInt32
    hw_src_id: UInt64
    band: Annotated[UInt32, Field(ge=1, le=5)]
    sample_rate: UInt64
    sample_rate_b: UInt64
    noise_diode_rising_holdoff: float
    noise_diode_rising_holdoff_b: float


class VCCSourceSelectStatus(FhsDataclass):
    source_select: UInt32
    test_select: bool


class VCCBiteControlStatus(FhsDataclass):
    band: UInt32
    start_time: UInt32
    sample_rate: UInt64
    speed: float


class VCCBiteToneGenStatus(FhsDataclass):
    sample_rate: UInt64
    frequency: float
    magnitude: float
    band: UInt64


class VCCBiteGaussianNoiseGeneratorStatus(FhsDataclass):
    mean: float
    std_dev: float


class VCCBiteNoiseDiodeStatus(FhsDataclass):
    sample_rate: UInt64
    switching_period: float
    seed: UInt32
    std_dev: float


class VCCBitePolarizationCouplerStatus(FhsDataclass):
    correlation_coefficient: float
    delay_enable: bool


class VCCBiteSPFRxPacketizerStatus(FhsDataclass):
    running: bool
    fifo_overflow_error: UInt32
    local_mac: UInt64
    remote_mac: UInt64
    ethertype: UInt32
    dish_id: UInt32
    hw_src_id: UInt64
    band: UInt32
    sample_rate: UInt64
    sample_rate_b: UInt64
    noise_diode_rising_holdoff: float
    noise_diode_rising_holdoff_b: float


##
# status class that will be populated by the APIs and returned to provide the status of VCC BITE
##
class VCCBiteManagerStatus(FhsDataclass):
    source_select: VCCSourceSelectStatus
    bite_control: VCCBiteControlStatus
    bite_tone_gen: VCCBiteToneGenStatus
    bite_noise_gen_polX: VCCBiteGaussianNoiseGeneratorStatus
    bite_noise_gen_polY: VCCBiteGaussianNoiseGeneratorStatus
    bite_noise_diode_polX: VCCBiteNoiseDiodeStatus
    bite_noise_diode_polY: VCCBiteNoiseDiodeStatus
    polarization_coupler: VCCBitePolarizationCouplerStatus
    spfrx_packetizer: VCCBiteSPFRxPacketizerStatus


class VCCBitePacketErrorInjectorStimulus(FhsDataclass):
    error_count: Annotated[UInt32, Field(ge=1, le=32)] = 1
    error_data_val: UInt32 = 0
    inject_flag_err: bool = False
    inject_data_err: bool = False
    inject_pkt_drop: bool = False


class VCCBiteManager:
    """VCC BITE manager."""

    source_select: VccDriverGRPCClient | VCCSourceSelectSimulator
    """:obj:`VccDriverGRPCClient | VCCSourceSelectSimulator`: The gRPC client or simulator for the VCC Source Select IP block."""

    bite_control: VccDriverGRPCClient | VCCBiteControlSimulator
    """:obj:`VccDriverGRPCClient | VCCBiteControlSimulator`: The gRPC client or simulator for the VCC BITE Control IP block."""

    bite_tone_gen: VccDriverGRPCClient | VCCBiteToneGenSimulator
    """:obj:`VccDriverGRPCClient | VCCBiteToneGenSimulator`: The gRPC client or simulator for the VCC BITE Tone Generator IP block."""

    gaussian_noise_gen_pol_x: VccDriverGRPCClient | VCCBiteGaussianNoiseGeneratorSimulator
    """:obj:`VccDriverGRPCClient | VCCBiteGaussianNoiseGeneratorSimulator`: The gRPC client or simulator
        for the Gaussian Noise Generator IP block for the X polarization.
    """

    gaussian_noise_gen_pol_y: VccDriverGRPCClient | VCCBiteGaussianNoiseGeneratorSimulator
    """:obj:`VccDriverGRPCClient | VCCBiteGaussianNoiseGeneratorSimulator`: The gRPC client or simulator
        for the Gaussian Noise Generator IP block for the Y polarization.
    """

    noise_diode_pol_x: VccDriverGRPCClient | VCCBiteNoiseDiodeSimulator
    """:obj:`VccDriverGRPCClient | VCCBiteNoiseDiodeSimulator`: The gRPC client or simulator for the Noise Diode IP block for the X polarization."""

    noise_diode_pol_y: VccDriverGRPCClient | VCCBiteNoiseDiodeSimulator
    """:obj:`VccDriverGRPCClient | VCCBiteNoiseDiodeSimulator`: The gRPC client or simulator for the Noise Diode IP block for the Y polarization."""

    polarization_coupler: VccDriverGRPCClient | VCCBitePolarizationCouplerSimulator
    """:obj:`VccDriverGRPCClient | VCCBitePolarizationCouplerSimulator`: The gRPC client or simulator for the Polarization Coupler IP block."""

    spfrx_packetizer: VccDriverGRPCClient | VCCBiteSPFRxPacketizerSimulator
    """:obj:`VccDriverGRPCClient | VCCBiteSPFRxPacketizerSimulator`: The gRPC client or simulator for the SPFRx Packetizer IP block."""

    packet_error_injector: VccDriverGRPCClient | VCCBitePacketErrorInjectorSimulator
    """:obj:`VccDriverGRPCClient | VCCBitePacketErrorInjectorSimulator`: The gRPC client or simulator for the Packet Error Injector IP block."""

    def __init__(
        self,
        logger: logging.Logger,
        grpc_host: str,
        grpc_port: str,
        simulation_mode: SimulationMode = SimulationMode.TRUE,
        card_name="",
        receptor_id="",
    ):
        self._simulation_mode = simulation_mode
        self.logger = logger
        self.grpc_host = grpc_host
        self.grpc_port = grpc_port
        self.card_name = card_name
        self.receptor_id = receptor_id

        if self._simulation_mode == SimulationMode.TRUE:
            self.source_select = VCCSourceSelectSimulator(self._get_simulator_id("source_select"), self.logger)
            self.bite_control = VCCBiteControlSimulator(self._get_simulator_id("bite_control"), self.logger)
            self.bite_tone_gen = VCCBiteToneGenSimulator(self._get_simulator_id("bite_tone_gen"), self.logger)
            self.gaussian_noise_gen_pol_x = VCCBiteGaussianNoiseGeneratorSimulator(self._get_simulator_id("bite_noise_gen_polX"), self.logger)
            self.gaussian_noise_gen_pol_y = VCCBiteGaussianNoiseGeneratorSimulator(self._get_simulator_id("bite_noise_gen_polY"), self.logger)
            self.noise_diode_pol_x = VCCBiteNoiseDiodeSimulator(self._get_simulator_id("bite_noise_diode_polX"), self.logger)
            self.noise_diode_pol_y = VCCBiteNoiseDiodeSimulator(self._get_simulator_id("bite_noise_diode_polY"), self.logger)
            self.polarization_coupler = VCCBitePolarizationCouplerSimulator(self._get_simulator_id("polarization_coupler"), self.logger)
            self.spfrx_packetizer = VCCBiteSPFRxPacketizerSimulator(self._get_simulator_id("spfrx_packetizer"), self.logger)
            self.packet_error_injector = VCCBitePacketErrorInjectorSimulator(self._get_simulator_id("packet_error_injector"), self.logger)
        else:
            # Firmware Mode
            self.source_select = self._create_grpc_client("source_select")
            self.bite_control = self._create_grpc_client("bite_control")
            self.bite_tone_gen = self._create_grpc_client("bite_tone_gen")
            self.gaussian_noise_gen_pol_x = self._create_grpc_client("bite_noise_gen_polX")
            self.gaussian_noise_gen_pol_y = self._create_grpc_client("bite_noise_gen_polY")
            self.noise_diode_pol_x = self._create_grpc_client("bite_noise_diode_polX")
            self.noise_diode_pol_y = self._create_grpc_client("bite_noise_diode_polY")
            self.polarization_coupler = self._create_grpc_client("bite_polarization_coupler")
            self.spfrx_packetizer = self._create_grpc_client("bite_spfrx_packetizer")
            self.packet_error_injector = self._create_grpc_client("packet_error_injector")

    def configure(self, config: VCCAllBandsConfigureVCCBiteArgin) -> int:
        """Configure the VCC BITE Manager."""

        # Gaussian Noise Generator Config
        gaussian_noise_gen_pol_x_config = VCCBiteGaussianNoiseGeneratorConfig(
            seed=config.source.noise_info.pol_x.seed,
            mean=config.source.noise_info.pol_x.noise_mean,
            std_dev=config.source.noise_info.pol_x.noise_std,
        )
        if self.gaussian_noise_gen_pol_x.configure(gaussian_noise_gen_pol_x_config.to_dict()) == 1:
            self.logger.error("Could not configure Gaussian Noise Generator polX")
            return 1

        gaussian_noise_gen_pol_y_config = VCCBiteGaussianNoiseGeneratorConfig(
            seed=config.source.noise_info.pol_y.seed,
            mean=config.source.noise_info.pol_y.noise_mean,
            std_dev=config.source.noise_info.pol_y.noise_std,
        )
        if self.gaussian_noise_gen_pol_y.configure(gaussian_noise_gen_pol_y_config.to_dict()) == 1:
            self.logger.error("Could not configure Gaussian Noise Generator polY")
            return 1

        # VCC BITE Tone Gen Config
        vcc_bite_tone_gen_config = VCCBiteToneGenConfig(
            sample_rate=config.receiver.dish_sample_rate,
            # TODO: If y driver is added, use the y values
            frequency=config.rfi[0].pol_x.frequency,
            magnitude=config.rfi[0].pol_x.scale,
            band=config.band,
        )
        if self.bite_tone_gen.configure(vcc_bite_tone_gen_config.to_dict()) == 1:
            self.logger.error("Could not configure VCC BITE Tone Gen")
            return 1

        # Polarization Coupler Config
        polarization_coupler_config = VCCBitePolarizationCouplerConfig(
            correlation_coefficient=config.source.pol_coupling_rho,
            delay_enable=config.source.pol_Y_1_sample_delay,
        )
        if self.polarization_coupler.configure(config=polarization_coupler_config.to_dict()) == 1:
            self.logger.error("Could not configure Polarization Coupler")
            return 1

        # TODO: Fix default values here
        # SPFRx Packetizer Config
        spfrx_packetizer_config = VCCBiteSPFRxPacketizerConfig(
            local_mac=0,
            remote_mac=0,
            ethertype=0xFEED,
            dish_id=convert_dish_id_str_to_uint16(config.receiver.dish_id),
            hw_src_id=0,
            band=config.band,
            sample_rate=config.receiver.dish_sample_rate,
            sample_rate_b=config.receiver.dish_sample_rate,
            noise_diode_rising_holdoff=0.0,
            noise_diode_rising_holdoff_b=0.0,
        )
        if self.spfrx_packetizer.configure(config=spfrx_packetizer_config.to_dict()) == 1:
            self.logger.error("Could not configure SPFRx Packetizer")
            return 1

        # Noise Diode config
        noise_diode_pol_x_config = VCCBiteNoiseDiodeConfig(
            sample_rate=config.receiver.dish_sample_rate,
            switching_period=config.receiver.noise_diode.dwell_time_us / 1e6,
            seed=config.source.noise_info.pol_x.seed,
            std_dev=config.source.noise_info.pol_x.noise_std * config.receiver.noise_diode.on_state_scaling_factor,
        )
        if self.noise_diode_pol_x.configure(noise_diode_pol_x_config.to_dict()) == 1:
            self.logger.error("Could not configure Noise Diode polX")
            return 1

        noise_diode_pol_y_config = VCCBiteNoiseDiodeConfig(
            sample_rate=config.receiver.dish_sample_rate,
            switching_period=config.receiver.noise_diode.dwell_time_us / 1e6,
            seed=config.source.noise_info.pol_y.seed,
            std_dev=config.source.noise_info.pol_y.noise_std * config.receiver.noise_diode.on_state_scaling_factor,
        )
        if self.noise_diode_pol_y.configure(noise_diode_pol_y_config.to_dict()) == 1:
            self.logger.error("Could not configure Noise Diode polY")
            return 1

        # VCC BITE Control Config
        vcc_bite_config = VCCBiteControlConfig(
            band=config.band,
            start_time=config.utc_start_time,
            sample_rate=config.receiver.dish_sample_rate,
            # TODO: Remove speed eventually
            speed=1,
        )
        if self.bite_control.configure(config=vcc_bite_config.to_dict()) == 1:
            self.logger.error("Could not configure VCC BITE Control")
            return 1

        # VCC Source Select Config
        vcc_source_select_config = VCCSourceSelectConfig(
            source_select=VCCDataSource.VCC_BITE,
            # TODO: In the future, Fix this default value and possibly get from config
            test_select=True,
        )
        if self.source_select.configure(config=vcc_source_select_config.to_dict()) == 1:
            self.logger.error("Could not configure VCC Source Select")
            return 1

        return 0

    def deconfigure(self, config: VCCAllBandsDeconfigureVCCBiteArgin | None = None) -> int:
        """Deconfigure the VCC BITE Manager."""

        config_dict = {}
        if config is not None:
            config_dict = config.to_dict()

        # stop before deconfiguring the ip blocks
        if self.stop() == 1:
            self.logger.error("Could not stop IP blocks before deconfigure()")
            return 1

        # VCC Source Select
        if self.source_select.deconfigure(config=config_dict) == 1:
            self.logger.error("Could not deconfigure VCC Source Select")
            return 1

        # VCC BITE Control
        if self.bite_control.deconfigure(config=config_dict) == 1:
            self.logger.error("Could not deconfigure VCC BITE Control")
            return 1

        # VCC BITE Tone Gen
        # TODO: uncomment when driver fixed
        self.logger.warning("Deconfigure currently broken for VCC BITE Tone Gen driver, skipping for now")
        # if self.bite_tone_gen.deconfigure(config=config_dict) == 1:
        #     self.logger.error("Could not deconfigure VCC BITE Tone Gen")
        #     return 1

        # Gaussian Noise Generator
        if self.gaussian_noise_gen_pol_x.deconfigure(config=config_dict) == 1:
            self.logger.error("Could not deconfigure Gaussian Noise Generator polX")
            return 1

        if self.gaussian_noise_gen_pol_y.deconfigure(config=config_dict) == 1:
            self.logger.error("Could not deconfigure Gaussian Noise Generator polY")
            return 1

        # Noise Diode
        if self.noise_diode_pol_x.deconfigure(config=config_dict) == 1:
            self.logger.error("Could not deconfigure Noise Diode polX")
            return 1

        if self.noise_diode_pol_y.deconfigure(config=config_dict) == 1:
            self.logger.error("Could not deconfigure Noise Diode polY")
            return 1

        # Polarization Coupler
        if self.polarization_coupler.deconfigure(config=config_dict) == 1:
            self.logger.error("Could not deconfigure Polarization Coupler")
            return 1

        # SPFRx Packetizer
        # TODO: uncomment when driver fixed
        self.logger.warning("Deconfigure currently broken for SPFRx Packetizer driver, skipping for now")
        # if self.spfrx_packetizer.deconfigure(config=config_dict) == 1:
        #     self.logger.error("Could not deconfigure SPFRx Packetizer")
        #     return 1

        return 0

    def start(self) -> int:
        """Start the VCC BITE Manager."""

        # VCC Source Select
        if self.source_select.start() == 1:
            self.logger.error("Could not start VCC Source Select")
            return 1

        # VCC BITE Control
        if self.bite_control.start() == 1:
            self.logger.error("Could not start VCC BITE Control")
            return 1

        # VCC BITE Tone Gen
        if self.bite_tone_gen.start() == 1:
            self.logger.error("Could not start VCC BITE Tone Gen")
            return 1

        # Gaussian Noise Generator
        if self.gaussian_noise_gen_pol_x.start() == 1:
            self.logger.error("Could not start Gaussian Noise Generator polX")
            return 1

        if self.gaussian_noise_gen_pol_y.start() == 1:
            self.logger.error("Could not start Gaussian Noise Generator polY")
            return 1

        # Noise Diode
        if self.noise_diode_pol_x.start() == 1:
            self.logger.error("Could not start Noise Diode polX")
            return 1

        if self.noise_diode_pol_y.start() == 1:
            self.logger.error("Could not start Noise Diode polY")
            return 1

        # Polarization Coupler
        if self.polarization_coupler.start() == 1:
            self.logger.error("Could not start Polarization Coupler")
            return 1

        # SPFRx Packetizer
        if self.spfrx_packetizer.start() == 1:
            self.logger.error("Could not start SPFRx Packetizer")
            return 1

        return 0

    def stop(self, force: bool = False) -> int:
        """Stop the VCC BITE Manager."""

        # VCC Source Select
        if self.source_select.stop() == 1:
            self.logger.error("Could not stop VCC Source Select")
            return 1

        # VCC BITE Control
        if self.bite_control.stop() == 1:
            self.logger.error("Could not stop VCC BITE Control")
            return 1

        # VCC BITE Tone Gen
        if self.bite_tone_gen.stop() == 1:
            self.logger.error("Could not stop VCC BITE Tone Gen")
            return 1

        # Gaussian Noise Generator
        if self.gaussian_noise_gen_pol_x.stop() == 1:
            self.logger.error("Could not stop Gaussian Noise Generator polX")
            return 1

        if self.gaussian_noise_gen_pol_y.stop() == 1:
            self.logger.error("Could not stop Gaussian Noise Generator polY")
            return 1

        # Noise Diode
        if self.noise_diode_pol_x.stop() == 1:
            self.logger.error("Could not stop Noise Diode polX")
            return 1

        if self.noise_diode_pol_y.stop() == 1:
            self.logger.error("Could not stop Noise Diode polY")
            return 1

        # Polarization Coupler
        if self.polarization_coupler.stop() == 1:
            self.logger.error("Could not stop Polarization Coupler")
            return 1

        # SPFRx Packetizer
        if self.spfrx_packetizer.stop() == 1:
            self.logger.error("Could not stop SPFRx Packetizer")
            return 1

        return 0

    def status(self, clear: bool = False) -> VCCBiteManagerStatus | None:
        """Get status for all the VCC BITE components."""
        # VCC Source Select
        status = self.source_select.status(clear=clear)
        if status is None:
            self.logger.error("Could not get status from VCC Source Select")
            return status
        vcc_source_select_status = VCCSourceSelectStatus.from_dict(status)

        # VCC BITE
        status = self.bite_control.status(clear=clear)
        if status is None:
            self.logger.error("Could not get status from VCC BITE Control")
            return status
        vcc_bite_status = VCCBiteControlStatus.from_dict(status)

        # VCC BITE Tone Gen
        status = self.bite_tone_gen.status(clear=clear)
        if status is None:
            self.logger.error("Could not get status from VCC BITE Tone Gen")
            return status
        vcc_bite_tone_gen_status = VCCBiteToneGenStatus.from_dict(status)

        # Gaussian Noise Generator
        status = self.gaussian_noise_gen_pol_x.status(clear=clear)
        if status is None:
            self.logger.error("Could not get status from Gaussian Noise Generator polX")
            return status
        gaussian_noise_gen_pol_x_status = VCCBiteGaussianNoiseGeneratorStatus.from_dict(status)

        status = self.gaussian_noise_gen_pol_y.status(clear=clear)
        if status is None:
            self.logger.error("Could not get status from Gaussian Noise Generator polY")
            return status
        gaussian_noise_gen_pol_y_status = VCCBiteGaussianNoiseGeneratorStatus.from_dict(status)

        # Noise Diode
        status = self.noise_diode_pol_x.status(clear=clear)
        if status is None:
            self.logger.error("Could not get status from Noise Diode polX")
            return status
        noise_diode_pol_x_status = VCCBiteNoiseDiodeStatus.from_dict(status)

        status = self.noise_diode_pol_y.status(clear=clear)
        if status is None:
            self.logger.error("Could not get status from Noise Diode polY")
            return status
        noise_diode_pol_y_status = VCCBiteNoiseDiodeStatus.from_dict(status)

        # Polarization Coupler
        status = self.polarization_coupler.status(clear=clear)
        if status is None:
            self.logger.error("Could not get status from Polarization Coupler")
            return status
        polarization_coupler_status = VCCBitePolarizationCouplerStatus.from_dict(status)

        # Spfrx Packetizer
        status = self.spfrx_packetizer.status(clear=clear)
        if status is None:
            self.logger.error("Could not get status from SPFRx Packetizer")
            return status
        spfrx_packetizer_status = VCCBiteSPFRxPacketizerStatus.from_dict(status)

        return VCCBiteManagerStatus(
            source_select=vcc_source_select_status,
            bite_control=vcc_bite_status,
            bite_tone_gen=vcc_bite_tone_gen_status,
            bite_noise_gen_polX=gaussian_noise_gen_pol_x_status,
            bite_noise_gen_polY=gaussian_noise_gen_pol_y_status,
            bite_noise_diode_polX=noise_diode_pol_x_status,
            bite_noise_diode_polY=noise_diode_pol_y_status,
            polarization_coupler=polarization_coupler_status,
            spfrx_packetizer=spfrx_packetizer_status,
        )

    def stimulate_packet_error_injector(self, stimulus: VCCBitePacketErrorInjectorStimulus) -> int:
        """Stimulate the Packet Error Injector with the provided stimulus."""
        if self.packet_error_injector.configure(stimulus.to_dict()) == 1:
            self.logger.error("Failed to stimulate Packet Error Injector")
            return 1
        return 0

    def _get_simulator_id(self, kind: str):
        return f"{self.card_name}_receptor{self.receptor_id}_{kind}_simulator"

    def _get_driver_id(self, kind: str):
        return f"{self.card_name}_receptor{self.receptor_id}_{kind}_driver"

    def _create_grpc_client(self, kind: str):
        return VccDriverGRPCClient(
            self._get_driver_id(kind),
            self.logger,
            self.grpc_host,
            self.grpc_port,
        )
