import logging
from unittest import mock

import pytest
import requests

from ska_mid_cbf_fhs_vcc.vcc_all_bands.utils.admin_online import VccAdminOnline


class TestVccAdminOnline:
    @pytest.fixture()
    def vcc_admin_online(self, logger: logging.Logger):
        yield VccAdminOnline(logger, False, "a", "9999", True)

    def test_check_emulator_ready_ok_returns_true(self, vcc_admin_online: VccAdminOnline):
        resp = requests.Response()
        resp.status_code = 200
        with mock.patch("requests.get", return_value=resp):
            assert vcc_admin_online.check_emulator_ready() is True

    def test_check_emulator_ready_not_ok_returns_false(self, vcc_admin_online: VccAdminOnline):
        resp = requests.Response()
        resp.status_code = 404
        with mock.patch("requests.get", return_value=resp):
            assert vcc_admin_online.check_emulator_ready() is False

    def test_check_emulator_ready_timeout_returns_false(self, vcc_admin_online: VccAdminOnline):
        with mock.patch("requests.get", side_effect=requests.exceptions.Timeout()):
            assert vcc_admin_online.check_emulator_ready() is False

    def test_check_controller_specific_emulation_mode(self, vcc_admin_online: VccAdminOnline):
        resp = requests.Response()
        resp.status_code = 200
        with mock.patch("requests.get", return_value=resp):
            assert vcc_admin_online.check_controller_specific() is True

    def test_check_controller_specific_simulation_mode(self, logger: logging.Logger):
        ao = VccAdminOnline(logger, True, "a", "9999", False)
        assert ao.check_controller_specific() is True
