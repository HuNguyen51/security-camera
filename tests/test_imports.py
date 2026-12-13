import importlib
import pkgutil

import security_camera


def test_all_modules_import():
    """Bắt lỗi cú pháp / import ở mọi module (kể cả module cần model mới chạy được)."""
    for mod in pkgutil.walk_packages(security_camera.__path__, "security_camera."):
        importlib.import_module(mod.name)
