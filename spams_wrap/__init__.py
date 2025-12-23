__all__ = ['spams_wrap', 'decomp', 'dictLearn', 'linalg', 'prox']

try:
    from importlib.metadata import PackageNotFoundError, version
except ImportError:  # pragma: no cover
    from importlib_metadata import PackageNotFoundError, version

try:
    __version__ = version('spams')
except PackageNotFoundError:  # pragma: no cover
    __version__ = '0+unknown'

from .spams_wrap import *
