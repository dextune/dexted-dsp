#!/usr/bin/env python3
"""Check installed CMake exports with fresh C++ and pure C consumers.

Uses the host compiler/toolchain already configured by the caller. Does not
publish anything or access the network. Runtime DLL lookup is explicit.
"""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]

# This translation unit must be compiled as C, independently of the existing
# C++ consumer. It deliberately includes only the installed public C header.
C_SOURCE = r'''
#include <dexted_dsp/c_api.h>
#include <stdio.h>
#include <string.h>
#ifdef __cplusplus
#error "The C ABI smoke must be compiled as C"
#endif

#define REQUIRE(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "C consumer failed at line %d: %s\n", __LINE__, #condition); \
        return 1; \
    } \
} while (0)

static void prepare_info(dexted_dsp_proof_info *info) {
    memset(info, 0, sizeof(*info));
    info->struct_size = (uint32_t)sizeof(*info);
    info->abi_version = DEXTED_DSP_PROOF_ABI_VERSION;
}

int main(void) {
    const float rows32[10] = {0.5f, 0, 0, 0, 0, 1.0f, 0, 0, 0, 0};
    const double rows64[10] = {0.5, 0, 0, 0, 0, 1.0, 0, 0, 0, 0};
    int decisions[2] = {99, 99};
    dexted_dsp_proof_info info;
    dexted_dsp_dyadic_leaf leaf;

    REQUIRE(dexted_dsp_biquad_f32(rows32, 1.0) == 1);
    REQUIRE(dexted_dsp_biquad_f64(rows64, 1.0) == 1);
    dexted_dsp_batch_f32(rows32, 2, 1.0, decisions);
    REQUIRE(decisions[0] == 1 && decisions[1] == 0);
    decisions[0] = decisions[1] = 99;
    dexted_dsp_batch_f64(rows64, 2, 1.0, decisions);
    REQUIRE(decisions[0] == 1 && decisions[1] == 0);
    REQUIRE(dexted_dsp_cascade_f32(rows32, 1, 1.0, 48, 20000) == 1);
    REQUIRE(dexted_dsp_cascade_f64(rows64, 1, 1.0, 48, 20000) == 1);

    prepare_info(&info);
    REQUIRE(dexted_dsp_cascade_proof_f32(rows32, 1, 1.0, 48, 20000,
            &info, NULL, 0) == DEXTED_DSP_PROOF_BUFFER_REQUIRED);
    REQUIRE(info.math_status == 1 && info.required_leaves == 1);
    REQUIRE((info.flags & DEXTED_DSP_PROOF_COMPLETE) == 0);
    prepare_info(&info);
    REQUIRE(dexted_dsp_cascade_proof_f32(rows32, 1, 1.0, 48, 20000,
            &info, &leaf, 1) == 1);
    REQUIRE((info.flags & DEXTED_DSP_PROOF_COMPLETE) != 0);
    REQUIRE(dexted_dsp_verify_cascade_cover_f32(rows32, 1, 1.0,
            &leaf, (size_t)info.required_leaves, info.degree, 2000000) == 1);
    REQUIRE(dexted_dsp_verify_cascade_cover_f32(rows32, 1, 0.5,
            &leaf, (size_t)info.required_leaves, info.degree, 2000000) == 0);

    prepare_info(&info);
    REQUIRE(dexted_dsp_cascade_proof_f64(rows64, 1, 1.0, 48, 20000,
            &info, NULL, 0) == DEXTED_DSP_PROOF_BUFFER_REQUIRED);
    REQUIRE(info.math_status == 1 && info.required_leaves == 1);
    REQUIRE((info.flags & DEXTED_DSP_PROOF_COMPLETE) == 0);
    prepare_info(&info);
    REQUIRE(dexted_dsp_cascade_proof_f64(rows64, 1, 1.0, 48, 20000,
            &info, &leaf, 1) == 1);
    REQUIRE(info.required_leaves == 1);
    REQUIRE((info.flags & DEXTED_DSP_PROOF_COMPLETE) != 0);
    REQUIRE(dexted_dsp_verify_cascade_cover_f64(rows64, 1, 1.0,
            &leaf, (size_t)info.required_leaves, info.degree, 2000000) == 1);
    leaf.reserved = 1;
    REQUIRE(dexted_dsp_verify_cascade_cover_f64(rows64, 1, 1.0,
            &leaf, (size_t)info.required_leaves, info.degree, 2000000) == 0);
    puts("installed pure C consumer: PASS (f32/f64 predicate, batch, proof, verifier)");
    return 0;
}
'''

C_PROJECT = '''cmake_minimum_required(VERSION 3.20)
project(DextedPureCConsumer LANGUAGES C CXX)
find_package(DextedDSP 0.1 CONFIG REQUIRED)
add_executable(dexted_c_consumer main.c)
target_link_libraries(dexted_c_consumer PRIVATE DextedDSP::dexted_dsp)
include(CTest)
add_test(NAME installed_pure_c_consumer COMMAND dexted_c_consumer)
'''


def run(*args: str, env=None) -> None:
    subprocess.run(list(args),check=True,env=env)


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir',type=Path,default=ROOT/'build')
    args=parser.parse_args()
    # Windows MSBuild/vctip can briefly retain handles after a successful CTest.
    # Best-effort temporary cleanup is safe on disposable CI runners; test errors
    # still propagate via subprocess.check=True.
    with tempfile.TemporaryDirectory(prefix='dexted-consumer-',
                                     ignore_cleanup_errors=(os.name == 'nt')) as temporary:
        folder=Path(temporary).resolve()
        prefix=folder/'install'
        run('cmake','--install',str(args.build_dir.resolve()),'--config','Release','--prefix',str(prefix))
        c_source=folder/'c-consumer'
        c_source.mkdir()
        (c_source/'main.c').write_text(C_SOURCE,encoding='utf-8')
        (c_source/'CMakeLists.txt').write_text(C_PROJECT,encoding='utf-8')
        env=os.environ.copy()
        env['PATH']=str(prefix/'bin')+os.pathsep+env.get('PATH','')
        # Also pass macOS/Linux shared-library lookups for bare CTest executables.
        env['LD_LIBRARY_PATH']=str(prefix/'lib')+os.pathsep+env.get('LD_LIBRARY_PATH','')
        env['DYLD_LIBRARY_PATH']=str(prefix/'lib')+os.pathsep+env.get('DYLD_LIBRARY_PATH','')
        for label, source in [('cpp',ROOT/'dev/examples/native_consumer'),('c',c_source)]:
            build=folder/(label+'-consumer-build')
            options=['cmake','-S',str(source),'-B',str(build),
                     '-DCMAKE_PREFIX_PATH='+str(prefix),'-DCMAKE_BUILD_TYPE=Release',
                     '-DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF',
                     '-DCMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY=OFF']
            vcpkg=os.environ.get('VCPKG_INSTALLATION_ROOT')
            if sys.platform=='win32' and vcpkg:
                options.extend(['-A','x64',
                                '-DCMAKE_TOOLCHAIN_FILE='+str(Path(vcpkg)/'scripts/buildsystems/vcpkg.cmake'),
                                '-DVCPKG_TARGET_TRIPLET=x64-windows'])
            run(*options)
            run('cmake','--build',str(build),'--config','Release')
            run('ctest','--test-dir',str(build),'-C','Release','--output-on-failure',env=env)
    print('installed CMake C++ and pure C consumers: PASS')


if __name__=='__main__':
    main()
