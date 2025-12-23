import os
# import platform
import sys

from setuptools import setup, Extension
from setuptools.command.build_ext import build_ext

import sysconfig
# from distutils.util import get_platform

def check_openmp():
    # see https://stackoverflow.com/questions/16549893/programatically-testing-for-openmp-support-from-a-python-setup-script/16555458#16555458
    import os, tempfile, textwrap, subprocess, shutil

    # see http://openmp.org/wp/openmp-compilers/
    omp_test = textwrap.dedent(
        r"""
        #include <omp.h>
        #include <stdio.h>
        int main() {
        #pragma omp parallel
        printf("Hello from thread %d over %d\n", omp_get_thread_num(), omp_get_num_threads());
        }
        """
    )

    try:
        tmpdir = tempfile.mkdtemp()
        filename = r'test.c'
        with open(os.path.join(tmpdir, filename), 'w') as file:
            file.write(omp_test)
        with open(os.devnull, 'w') as fnull:
            result = subprocess.call(
                ['cc', '-fopenmp' ,'-o',
                 os.path.join(tmpdir, "exec"),
                 os.path.join(tmpdir, filename)],
                stdout=fnull, stderr=fnull
            )
    except:
        result = 1
    finally:
        shutil.rmtree(tmpdir)
    # output : 0 if ok, 1 if not
    return result

def _split_env_paths(value: str):
    if not value:
        return []
    return [p for p in value.split(os.pathsep) if p]


def _split_env_args(value: str):
    """Split a string of args like: "-Wl,--as-needed -lm"."""
    if not value:
        return []
    return value.split()


def _split_env_libs(value: str):
    """Split a list of libraries from an env var.

    Accepts comma and/or whitespace separated values.
    """
    if not value:
        return []
    # allow: "openblas" or "blas,lapack" or "blas lapack"
    return [x for x in value.replace(',', ' ').split() if x]


def _env_truthy(value: str) -> bool:
    return value.strip().lower() not in {"0", "false", "no", "off", ""}


def get_config():
    # Import numpy here, only when headers are needed
    import numpy as np

    incs = ['spams_wrap']
    for x in ['linalg', 'prox', 'decomp', 'dictLearn']:
        incs.append(os.path.join('spams_wrap', x))

    # NumPy + Python headers
    incs.append(np.get_include())
    incs.append(sysconfig.get_path('include'))

    # Optional user overrides
    incs.extend(_split_env_paths(os.environ.get('SPAMS_INCLUDE_DIRS', '')))

    cc_flags = ['-fPIC', '-Wunused-variable', '-Wno-uninitialized']
    if sys.maxsize > 2**32:
        cc_flags.append('-m64')
    else:
        cc_flags.append('-m32')

    # linking flags
    link_flags = []

    # BLAS/LAPACK
    libs = []
    libdirs = _split_env_paths(os.environ.get('SPAMS_LIBRARY_DIRS', ''))

    env_libs = os.environ.get('SPAMS_BLAS_LIBS', '')
    if env_libs:
        libs.extend(_split_env_libs(env_libs))
    else:
        if sys.platform == 'darwin':
            # Apple Accelerate provides BLAS+LAPACK
            link_flags.extend(['-framework', 'Accelerate'])
        else:
            libs.extend(['blas', 'lapack'])

    # Extra flags (escape hatch)
    cc_flags.extend(_split_env_args(os.environ.get('SPAMS_EXTRA_COMPILE_ARGS', '')))
    link_flags.extend(_split_env_args(os.environ.get('SPAMS_EXTRA_LINK_ARGS', '')))

    # OpenMP
    #
    # Some OpenBLAS builds (USE_OPENMP=0) emit a runtime warning when called from
    # OpenMP regions. We keep OpenMP enabled by default for performance, but
    # provide a build-time escape hatch:
    #   - SPAMS_DISABLE_OPENMP=1  (force off)
    #   - SPAMS_USE_OPENMP=0/1    (explicit on/off)
    disable_openmp = os.environ.get('SPAMS_DISABLE_OPENMP', '')
    use_openmp = os.environ.get('SPAMS_USE_OPENMP', '')

    enable_openmp = True
    if disable_openmp:
        enable_openmp = False
    elif use_openmp:
        enable_openmp = _env_truthy(use_openmp)

    if enable_openmp and check_openmp() == 0:
        cc_flags.append('-fopenmp')
        link_flags.append('-fopenmp')

    return incs, libs, libdirs, cc_flags, link_flags


class CustomBuildExtCommand(build_ext):
    """ build_ext command to use when numpy headers are needed. """

    def run(self):
        # Now that the requirements are installed, get everything from numpy
        incs, libs, libdirs, cc_flags, link_flags = get_config()

        # Add everything requires for build
        self.extensions[0].include_dirs.extend(incs)
        self.extensions[0].libraries.extend(libs)
        self.extensions[0].library_dirs.extend(libdirs)

        self.extensions[0].extra_compile_args.extend(cc_flags)
        self.extensions[0].extra_link_args.extend(link_flags)

        # Call original build_ext command
        build_ext.run(self)


def get_extension():
    # Generic initialization of the extension
    spams_wrap = Extension(
        'spams_wrap._spams_wrap',
        sources=['spams_wrap/spams_wrap.cpp'],
        define_macros=[
            # Build against NumPy 2.x but target the 1.19 C-API feature set.
            # (NumPy 2 defaults to this, but we keep it explicit.)
            ('NPY_TARGET_VERSION', 'NPY_1_19_API_VERSION'),
        ],
        extra_compile_args=[
            '-DNDEBUG',
            '-DUSE_BLAS_LIB',
            '-std=c++11',
        ],
        language='c++',
        depends=['spams_wrap/spams.h'],
    )

    return [spams_wrap]


# project root directory
this_directory = os.path.abspath(os.path.dirname(__file__))

# version number
with open(os.path.join(this_directory, "version"), encoding="utf-8") as v:
    current_version = v.read().rstrip()

# package description
with open(os.path.join(this_directory, 'README.md'), encoding='utf-8') as f:
    long_description = f.read()

# setup config
opts = dict(
    name='spams',
    version=current_version,
    description='Python interface for SPAMS',
    long_description=long_description,
    long_description_content_type='text/markdown',
    author='Julien Mairal',
    author_email='spams.dev@inria.fr',
    url='https://thoth.inrialpes.fr/people/mairal/spams/',
    project_urls={
        "Bug Reports": "https://github.com/getspams/spams-python/issues",
        "Source": "https://github.com/getspams/spams-python",
    },
    license='GPLv3',
    python_requires='>=3.10',
    install_requires=['numpy>=1.19', 'Pillow>=6.0', 'scipy>=1.0'],
    packages=['spams_wrap', 'spams', 'spams.tests'],
    cmdclass={'build_ext': CustomBuildExtCommand},
    ext_modules=get_extension(),
    package_data={
        "spams": ["data/*.png", "version"]
    },
    zip_safe=True
)

setup(**opts)
