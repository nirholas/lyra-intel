"""Pytest configuration for Lyra Intel tests."""

import sys
from pathlib import Path

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))


try:
    import pytest_asyncio  # noqa: F401
except ImportError:
    import asyncio
    import inspect

    import pytest

    @pytest.hookimpl(tryfirst=True)
    def pytest_pyfunc_call(pyfuncitem):
        """Run coroutine tests with asyncio when pytest-asyncio is not installed.

        The dev extra installs pytest-asyncio, which owns this job. A bare
        ``pip install -e . pytest`` environment would otherwise skip every async
        test instead of running it.
        """
        if not inspect.iscoroutinefunction(pyfuncitem.obj):
            return None
        kwargs = {name: pyfuncitem.funcargs[name] for name in pyfuncitem._fixtureinfo.argnames}
        asyncio.run(pyfuncitem.obj(**kwargs))
        return True
