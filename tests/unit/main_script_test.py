from pathlib import Path
from unittest import mock

import pytest

from ska_mid_cbf_fhs_vcc.fhs_vcc_stack_device_server import dir_size, wait_for_download_completion


class TestMainScript:
    def test_dir_size_ok(self):
        assert dir_size(Path("tests/test_data")) > 0

    def test_dir_size_fnf(self):
        with mock.patch("pathlib.Path.stat", side_effect=FileNotFoundError("mock_fnf_err")):
            assert dir_size(Path("tests/test_data")) == 0

    def test_dir_size_no_permission(self):
        with mock.patch("pathlib.Path.stat", side_effect=PermissionError("mock_perm_err")):
            assert dir_size(Path("tests/test_data")) == 0

    def test_wait_for_download_completion(self):
        def size_gen():
            yield 1
            yield 2
            yield 3
            while True:
                yield 4

        with mock.patch(
            "ska_mid_cbf_fhs_vcc.fhs_vcc_stack_device_server.dir_size",
            side_effect=size_gen(),
        ) as mock_dir_size:
            mock_dir_size.reset_mock()
            wait_for_download_completion(Path("tests/test_data"), 1)
            assert mock_dir_size.call_count == 5

    def test_wait_for_download_completion_bad_path(self):
        with (
            mock.patch("ska_mid_cbf_fhs_vcc.fhs_vcc_stack_device_server.dir_size") as mock_dir_size,
            pytest.raises(SystemExit),
        ):
            mock_dir_size.reset_mock()
            wait_for_download_completion(Path("pytest.ini"), 1)
            mock_dir_size.assert_not_called()
