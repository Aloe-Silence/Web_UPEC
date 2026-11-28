"""License lifecycle tests using a fake native module, not real credentials."""

import importlib.util
from pathlib import Path
from types import ModuleType
import unittest
from unittest.mock import Mock, patch


def load_service(native):
    path = Path(__file__).resolve().parents[1] / 'pipeline_dbn_service.py'
    spec = importlib.util.spec_from_file_location('_upec_service_under_test', path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict('sys.modules', {'pysmile': native}):
        spec.loader.exec_module(module)
    return module


class LicenseTests(unittest.TestCase):
    def native(self, error=None):
        native = ModuleType('pysmile')
        native.License = Mock(side_effect=error)
        return native

    def test_repeated_calls_and_module_reload_share_native_state(self):
        native = self.native()
        with patch.dict('os.environ', {'PYSMILE_LICENSE': 'dummy'}, clear=True):
            first = load_service(native)
            first._initialize_pysmile_license()
            first._initialize_pysmile_license()
            second = load_service(native)
            second._initialize_pysmile_license()
        native.License.assert_called_once_with(b'dummy')
        self.assertIs(first._LICENSE_LOCK, second._LICENSE_LOCK)

    def test_native_already_initialized_is_idempotent(self):
        native = self.native(RuntimeError('License already initialized.'))
        with patch.dict('os.environ', {'PYSMILE_LICENSE': 'dummy'}, clear=True):
            service = load_service(native)
            service._initialize_pysmile_license()
            service._initialize_pysmile_license()
        self.assertTrue(native._upec_license_initialized)
        self.assertEqual(native.License.call_count, 1)

    def test_invalid_license_is_not_suppressed_or_marked_initialized(self):
        native = self.native(RuntimeError('Invalid license'))
        with patch.dict('os.environ', {'PYSMILE_LICENSE': 'dummy'}, clear=True):
            service = load_service(native)
            with self.assertRaisesRegex(RuntimeError, 'Invalid license'):
                service._initialize_pysmile_license()
        self.assertFalse(getattr(native, '_upec_license_initialized', False))

    def test_base64_and_key(self):
        native = self.native()
        with patch.dict('os.environ', {'PYSMILE_LICENSE_B64': 'ZHVtbXk=',
                                     'PYSMILE_LICENSE_KEY': '1,2,3'}, clear=True):
            load_service(native)._initialize_pysmile_license()
        native.License.assert_called_once_with(b'dummy', [1, 2, 3])

    def test_local_license_initializer(self):
        native = self.native()
        local = ModuleType('pysmile_license')
        local.apply_pysmile_license = Mock()
        with patch.dict('os.environ', {}, clear=True), \
                patch.dict('sys.modules', {'pysmile_license': local}):
            service = load_service(native)
            service._initialize_pysmile_license()
            service._initialize_pysmile_license()
        local.apply_pysmile_license.assert_called_once_with(native)


if __name__ == '__main__':
    unittest.main()
