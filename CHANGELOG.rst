###########
Change Log
###########

All notable changes to this project will be documented in this file.
This project adheres to `Semantic Versioning <http://semver.org/>`_.

0.8.3
*****
* CIP-6724: Add WIB state monitoring:

  * Update the ``WidebandInputBufferManager`` to add the ``ClearFaultsIPBlockManagerMixin`` mixin class,
    which adds the ``clear_faults()`` and ``clear_fault_counters()`` methods.
  * Update the ``WidebandInputBufferSimulator`` to inherit from ``ClearFaultsSimulatorApi``,
    which adds the ``clear_faults()`` and ``clear_fault_counters()`` methods.
  * Add the ``state_run`` flag to the WIB status dataclass and simulator ``status()`` return value.
  * Add checks to the ``state_run`` field when polling the WIB status to determine whether the IP block
    is in a running state or a reset state. Move the relevant component status to ``HealthState.FAILED``
    if ``state_run`` transitions from ``True`` to ``False`` (i.e. the WIB stops running unexpectedly).
    If it returns to ``True`` for three polls in a row, move the component status back to ``HealthState.OK``
    and call ``clear_faults()`` to reset the ``link_failure``/ ``buffer_overflow`` sticky bits on the IP block.
  * Each time the Bit Error Rate is calculated, call ``clear_fault_counters()`` to reset the packet drop/error counters on the IP block.

* Update the VCC BITE manager to interface with the Packet Error Injector driver,
  and add the new ``VCCBiteInjectPacketError`` fast command such that it can be stimulated on demand via Tango.
* Various naming and formatting updates to VCC BITE component classes and variables, for clarity and consistency.
* Additional naming updates as required to support ska-mid-cbf-fhs-common version 0.11.0.

0.8.2
*****
* CIP-6840: Update power attributes:

  * Update power measurements to support NaN all the way down instead of converting to 0. This includes the values reported in various attributes.
  * Update existing FS power attributes to return a variable length array (10 or 26) depending on the configured band,
    instead of always returning a length-26 array padded with 0s.
  * Add the ``wbDbOffset`` and ``fsDbOffset`` attributes, specifying the offsets in dB which are now subtracted
    from ALL wideband and FS power attribute values, respectively (excluding headroom). Currently set to a constant value of -66.0 dB.
  * Add the ``freqWidth`` attribute specifying the width of all FS in MHz, currently a constant.
  * Add the ``centerFreq`` attribute specifying the center frequency of each FS in MHz, calculated during ConfigureScan.
  * Add the ``hrMetadata`` attribute specifying the start and end frequencies of each FS in MHz, calculated during ConfigureScan.
  * Add the ``hrTimestamp`` attribute specifying the timestamp of the most recent power measurement.

* Temporarily update the B123 VCC status dataclass to support the driver status format.
* Update the Frequency Shifter config dataclass to take a sample rate to support the driver.
* Move WIB constants into a global ``helpers/constants.py`` file alongside some new constants.

0.8.1
*****
* CIP-6814: Disable Ethernet health state monitoring when VCC BITE is in use.
  Monitoring is turned off after ``ConfigureVccBite`` and turned back on after ``DeconfigureVccBite``.
* Minor naming updates as required to support ska-mid-cbf-fhs-common version 0.10.0.

0.8.0
*****
* CIP-6479: Updates for gRPC integration:

  * Update ``firmware_ip_block_id``'s to match actual driver names.
  * Add the ``grpc_host``, ``grpc_port``, ``fpga_card_id``, and ``receptor_id`` device properties to the ``VCCAllBandsController``.
  * Add configuration for the gRPC controller to the chart values file.
  * Add the ``VccDriverGRPCClient`` which sets up VCC-specific gRPC info for a driver, and include it as the FW API class when instantiating the IP block managers.
  * Update the ``ConfigureVccBite`` schema to expect certain fields as floats insead of integers.
  * Update various VCC Bite dataclass field types.
  * Update the ``VCCBiteManager`` to take in a ``grpc_host``, ``grpc_port``, ``card_name``, and ``receptor_id``,
    and use the ``VccDriverGRPCClient`` for the IP block APIs in FW mode.
  * Update the WIB expected status format to tentatively support both FW and emulators, until the emulator status format is updated to match the driver.

* CIP-6754: Power measurement & averaging:

  * Add the ``VccControllerGRPCClient`` which is a controller-level client that does not correspond to any particular IP block or driver
    nor adhere to the driver API protocol.

    * This includes the ``read_power()`` method which hits the ``read_power`` endpoint on the gRPC server. 
    * Also add the corresponding ``VccControllerGRPCClientSim`` simulator class.

  * Add various dataclasses used for storing power measurements:

    * ``VCCPowerMeasurement``: Contains a single 1-second power measurement for a single polarization.
    * ``VCCXYPowerMeasurements``: Contains a single 1-second power measurement (``VCCPowerMeasurement``) for each polarization, plus the weight of the measurement.
    * ``VCCPowerMeasurementResponse``: Contains the 1-second power measurements and weights (``VCCXYPowerMeasurements``) for all power meters for a particular timestamp.
    * ``VCCAveragedPowerMeasurement``: Contains a power measurement averaged across one or more 1-second measurements for a single polarization.
      Also supports applying a gain value without modifying the original measurements.
    * ``VCCXYAveragedPowerMeasurements``: Contains a power measurement averaged across one or more 1-second measurements (``VCCAveragedPowerMeasurement``) for each polarization.

  * Add the ``VCCXYPowerAccumulator`` class, which accumulates power measurement data and computes a weighted average on request.
  * Add power meter polling to the ``VCCAllBandsComponentManager``, which reads from the power meters every second,
    using a set of ``VCCXYPowerAccumulator``s to independently accumulate and average power measurements over the configured averaging period for each power meter.
    In FW mode the reads are done via a single gRPC ``read_power`` call.
  * Add the ``widebandPower1``, ``widebandPower2``, ``widebandLabels``, ``vccPower``, ``ndOnPower``, ``ndOffPower``, and ``headrooms`` attributes,
    storing data retrieved from the power meters.
  * Update the ``vccGains`` attribute to provide the gain values *per Frequency Slice*, converted to dB
    (previously this was just a copy of the list of linear coarse channel gains from the configuration).
  * Update the ``ConfigureScan`` schema to specify power meter ``averaging`` as a positive integer instead of an unbounded float.
  * Remove the ``AutoSetFilterGains`` command as it is no longer used or supported. The functionality may be eventually re-implemented for ``AutoSetTCBGain``,
    however this is currently undecided.

    * Additionally remove the ``requestedRFIHeadroom`` Tango attribute.

  * Update various configurations to configure FS 9-18 in band 1-2 instead of FS 1-10.
    Note that the VCC Stream Merge has not yet been updated to correctly support this, which will be completed in a future work package.

* Remove ``config_dataclass`` from all IP block managers as it was removed from the base class (due to being completely unused).
* Change the ``FrequencyBandEnum`` to use the values 1-6 internally instead of 0-5, as most (all?) places calling for an integer band expect the former.
* ConfigureScan no longer blocks out all configuration when in simulation mode, allowing for much more extensive unit testing.
* Add significantly more unit tests, bringing code coverage for the repository up to 100%.

0.7.2
*****
* CIP-6726: Integrate FHS common interface updates

  * Added FTileEthernet IP block initialization with a post start_communicating hook
  * Moved all WIB manager calls outside of the simulationMode check
  * Updated the WIB Manager's get_status function for the FhsHealthMonitor changes
  * Added unit tests to validate the behaviour of the VCCAllBandsController's healthInfo attribute

0.7.1
****
* CIP-6681: Improves using external defs of the vlan mappings. Now if specified, will not deploy the configmap, enabling it to be specified by other charts.

0.7.0
*****
* CIP-6575:

  * Update to ska-mid-cbf-fhs-common 0.7.0, which contains several breaking changes,
    including moving from dataclasses_json to Pydantic for dataclass definitions and validation.
  * Basic type-checking using Pyright is now mandatory and will be enforced in the CI pipeline. You can run this locally via ``make python-typecheck``.
    Refer to the README for workspace-level settings you can add to VS Code to show (most) type-checker errors as you work.
    This enables us to catch unexpected errors caused by type mismatches more quickly, rather than only finding such issues after a full deployment cycle,
    and thus should reduce the overall amount of time spent debugging.
  * Add a temporary patch for ``WidebandInputBufferManager.stop()`` in emulation mode, which waits for the emulator to enter a fully stopped state before returning.
    This will be adjusted after a future driver + emulator update to expose this fully stopped state via ``status()``.
  * Add the ``teardown()`` method to the ``VCCAllBandsComponentManager``, required by the updated base class.
  * Update ``ConfigureScan`` to trigger a return to ``FhsState.NOT_CONFIGURED`` state if configuration is unsuccessful.
  * Update most simulators to return dicts directly instead of doing pointless JSON operations.
  * Add emulator readiness to the ``VccAdminOnline`` checks.
  * Move LRC command result buffer insertions after task callbacks to avoid a race condition.
  * Fix the ``configurationState`` attribute to correctly return the enum value rather than the label (``DevEnum`` type only supports integer/IntEnum values).
  * Ensure the DISH ID sent to the SPFRx Packetizer in VCC BITE is in its integer representation rather than a string.
  * Update certain status dataclasses that did not match the actual values currently provided by emulators.
    Note that due to some discrepancies between the drivers and emulators, these will likely be updated again in the near future
    once consistent data structures have been finalized.
  * Remove all references to the deprecated ``ska_control_model.AdminMode`` enum
    in favor of the new ``ska_control_model.future.AdminMode`` which removes the ``OFFLINE`` state.
  * Remove the unused ``fsp`` field from the ``ConfigureScan`` test data.
  * Fix VCC BITE test data to provide integers to certain integer fields where floats were actually being provided instead.
  * Ensure the Bit Error Rate health state in the ``WidebandInputBufferManager`` is calculated immediately before waiting the first 30-second interval
    (otherwise it stays UNKNOWN for the full 30 seconds even if the WIB is fine).
  * Various miscellaneous updates to address potential issues found by enabling stricter type-checking.

0.6.9
****
* CIP-6593: Added BER attribute to All Bands Controller/WIB Manager

0.6.8
*****
* CIP-6593: 

  * Swap to use "vlan_alias" in configurescan rather than directly providing "vlan_id", add basic file for these mappings.
  * Enables mappings to be specified via Charts, under the vcc_product_definition section. 
  * Added vlanLookup attribute to enable validation of these mappings.

0.6.7
*****
* CIP-6600: ICD updates, All Bands Controller CM constructor missing parameter caught. Code rearranged with alphabetical command/attribute definitions.

0.6.6
*****
* CIP-5111: Remove obsolete bmcEndpointIp and rename networkSwitchId to switchIp in values.yaml

0.6.5
*****
* CIP-6651: Update to ska-mid-cbf-fhs-common v0.6.2 to remove Obs device simulation.

0.6.4
*****
* CIP-6650: 

  * Update to ska-mid-cbf-fhs-common 0.6.1 to support emulator changes and how VCC pods will communicate with Emulator pods
  * Replace ``emulator_base_url`` with ``emulator_port`` in unit tests, and ``emulatorBaseUrl`` with ``emulatorPort`` in helm values and templates accordingly


0.6.3
*****
* CIP-6640: Ensure certifi minimum version 2026.10.23 for certificate vulnerability patch

0.6.2
*****
* CIP-6640: Update SKA python runtime image to 1.1.4 to address certificate vulnerability

0.6.1
*****
* CIP-6640: Update SKA base image to 1.1.4 to address certificate vulnerability
* Explicitly update minimum required python version to 3.13 (was technically already required due to certain features in use).
* Migrate linter/formatter from isort/black/flake8/pylint to ruff, and fix linting/formatting to match.
* Update pipeline to use uv stages and remove the no-longer-needed CI image.
* The "devcommon" docker image has been removed; to use a custom version of FHS common, push it to GitLab first.

0.6.0
*****
* CIP-6263:

  * Moved common BAR params into the global section of the values.yaml
  * Moved the template for the bar secret into its own file: bar-secret.yaml
  * Each VCC unit will have its own bitstream download job. This allows the deployment repo to set diff bitstream versions for each VCC unit

0.5.0
*****
* CIP-6553: Removed Scan, EndScan, and ObsReset commands from All bands device, as well as all traces of the ObsState model.
* CIP-6553: WIB stops before configuration when sample rate changes.
* Updated k8s-deploy make target to work with latest ska-cicd-makefile commit.

0.4.5
*****
* Migrating from poetry to UV
* Removing dependency on kubectl. 

0.4.4
*****
* CIP-6475: Update to ska-mid-cbf-fhs-common 0.5.0

  * Update scan sequence commands to replace functionality that was removed from the common library
  * Naming updates for clarity
  * Miscellaneous code cleanup

0.4.3
*****
* CIP-6551: Updated ConfigureScan config schema to better align with ICD, including removing the samples_per_frame field.

0.4.2
*****
* CIP-6279: update sim-device for ConfigureVCCBite and DeconfigureVCCBite

0.4.1
*****
* Fix broken Dockerfile, now using python 3.14 everywhere.

0.4.0
*****
* CIP-6242: Use new Redis-based emulator status cache for status() API calls in emulation mode. The minimum compatible emulator version is 1.0.0.

0.3.20
******
* CIP-5560: Update CI pipeline and dependencies to correctly use python3.12

0.3.19
******
* CIP-5560: 

  * Update ska-mid-cbf-fhs-common to 0.3.9 for updated simulator behaviour
  * Dockerfile changes to get python 3.12 installed into the vcc container

0.3.18
******
* CIP-6288: Add VCC Bite functionality

0.3.17
******
* CIP-5845: Bumped ska-mid-cbf-fhs-common to 0.3.7 for abstracted HealthInfo

0.3.16
******
* CIP-5925: switch from using abort_commands to abort_tasks, ObsReset takes full JSON str input

0.3.15
******
* CIP-6276: Update FQDN name

0.3.14
*******
* CIP-6277: updated version reporting

0.3.13
******
* CIP-5856: Switch to downloading bitstream from BAR instead of CAR
* CIP-5528: Make simulator healthState sticky and push override events
            Auto-set adminMode to ONLINE via FhsBaseDevice

0.3.12
******
* Revert boogie image version to 0.2.7 due to a discovered breaking issue in 0.2.8

0.3.11
******
* Fetch tango boogie image from harbor instead of gitlab + update version

0.3.10
******
* CIP-5078: Enable HealthState for VCC All Bands Simulation

0.3.9
*****
* CIP-5528: Moved LRC results buffer into base simulator class

0.3.8
*****
* CIP-5784: Add new transitions for end scan and scan command failures to go back to the previous state instead of incorrectly transitioning to the next state
* CIP-5553: Add LongRunningCommandResultBuffer and add transaction_id_per_command dictionary to VCC All bands component manager
* CIP-5574:
  * Create new schema for End Scan command and update its usage
  * Update scan command schema to include subarray id
* CIP-5555:
  * Update deployment to use dict of available bitstreams + per-unit selection from the dict
  * Allow enabling/disabling bitstream PV in values.yaml

0.3.7
*****
* CIP-5511: Move Obs state machine checks into VCC from common. This is required as FSP controller does not require a state machine
  Change gotoidle deconfigure's input parameters to be go to idle schema instead of transaction id

0.3.6
*****
* CIP-5457: Updated bitstream pv to share common name between vcc / fsp

0.3.5
*****
* CIP-4349: tested UpdateSubarrayMembership command pushing subarrayID change events in standalone simulation
* CIP-2768: Use dataclass for VCC controller config 
* CIP-4496: Updates to Wideband Input Buffer manager to support emulator changes
* CIP-4382: Upgrade ska-tango-base to version 1.3.2, disable PV if bitstream download disabled
* CIP-5371: Fixed linkage urls caused due to gitlab repository migrations
* CIP-5329: Upgrade to ska-tango-base v1.4.2 via ska-mid-cbf-fhs-common v0.2.11

0.3.4
*****
* CIP-5256: Bring back functionality for GoToIdle to deconfigure all ip block managers and for ObsReset
  to recover all ip block managers. This functionality was accidentally removed in a previous refactor.

0.3.3
******
* transaction id has been added to the AutoSetFilterGains command in this repository and
  ConfigureScan, Scan, EndScan, GoToIdle, and ObsReset commands in the common repository as an input field,
  leading to the following changes in command input parameters:
    ConfigureScan: Remains the same
    Scan: int to str
    EndScan: void to str
    GoToIdle: void to str
    ObsReset: void to str
    AutoSetFilterGains: list[float] to str
  This repository has been updated to use the new command input parameters from common

0.3.2
******
* Update make submodule to fix SKA pipeline bug

0.3.1
******
* CIP-4104: Update FHS-VCC sim and tests for override queueing
* CIP-4159: Update to use common linter

0.3.0
******
* CIP-4104: Update FHS-VCC sim and tests for override queueing
* CIP-3737, CIP-4014, CIP-4015, CIP-4053, CIP-4054, CIP-4058: Refactor to use new common base classes which eliminate all low-level Tango devices.

0.2.2
******
* CIP-3286: added field to values.yaml that allows for changing the storage class type for the pv
* CIP-3286: updated makefile so on minikube=true default the storage class to minikubes standards storage class

0.2.1
******
* CIP-3690: Updates for Poetry v2
* CIP-2856: remove frequency band offset for stream2 from required schema
* CIP-3707: Update WIB Device to include Link failure and packet loss handling
* CIP-3286: Fixed a bug when creating physical volume and updated naming of pods

0.2.0
******
* CIP-3575: Add AutoSetFilterGains command & related attributes + test updates
* CIP-3265: Updated helm chart deployment to be by vcc units and fixed helm chart bugs

0.1.1
******
* CIP-3473: FHS-Common - Update Low Level DS Base class to remove obs state
* CIP-3524: FHS VCC-MCS ICD - Updates for FDR
* CIP-3153: FHS VCC SW - Packetizer Design
* CIP-3232: Update VCC DD - Section 6
* CIP-3145: Create common repository for shared FHS tango devices
* CIP-3113: FHS Infrastructure - Refactor deployment to use InitContainers
* CIP-3172: H1 - Update FHS System Tests for Power Meter + Packetizer integration
* CIP-3174: FHS VCC - Power meter Tango Device implementation
* CIP-3141: Update Boogie image to SKA version

0.1.0
******
* CIP-3106: FHS VCC - ObsReset implementation
* CIP-3109: FHS Bitstreams - Update deployment to handle multiple bitstreams
* CIP-3045: FHS VCC - Initial HealthState implementation (WIB)
* CIP-3104: H1 - Reconfigure from FAILURE test
* CIP-3018: FHS VCC - Abort command implementation
* CIP-3102: FHS VCC -  DishID conversion unit tests
* CIP-3105: H1 - Split configuration test
* CIP-3059: FHS VCC ConfigureScan - Error handling & cleanup on failure
* CIP-3052: FHS VCC & Tests- Attribute updates & DishID conversion port
* CIP-3044: FHS VCC: override adminMode to push change events and update H1 tests

0.0.2
******
* CIP-3052: FHS VCC & Tests- Attribute updates
* CIP-2920: H1 - Reporting implementation
* CIP-3019: H1 - Scan failure tests
* CIP-3032: FHS VCC - Refactor helm charts
* CIP-2993: FHS VCC - Drivers update for Agilex Detri definition
* CIP-3010: Initial DishID implementation
* CIP-2957: H1 - Implement test runner + initial tests
* CIP-2989: FHS VCC - GoToIdle implementation
* CIP-2954: Investigate volumes for storing bitstream tar
* CIP-2574: Create initial ICD for top-level FHS VCC devices
* CIP-2975: FHS VCC - Update FHS stack / Emulators to use volumes for bitstream
* CIP-2888: H1 - Develop deployment validation tests
* CIP-2449: FW API - VCC-VCC software-firmware interface definition
* CIP-2834: Initial FHS-VCC Tango Device server unit tests
* CIP-2882: Document FW workspace integration emulator & drivers

0.0.1
******
* Initial release.
