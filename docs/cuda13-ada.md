# CUDA 13 / Ada change report

This fork was validated on 2026-12-08 against upstream commit
`6bf8059ef075eb1622298395866b0bd02375e1d9`. It updates the CUDA build and
compression dispatch without changing the elliptic-curve or hashing algorithms.

## Build on Windows

Tested environment:

| Component | Version / device |
| --- | --- |
| OS | Windows 11, x64 |
| GPU | NVIDIA GeForce RTX 4070 Ti SUPER, 16 GiB, compute capability 8.9 |
| Driver | 610.88 |
| CUDA Toolkit | 13.0.88 |
| Host compiler | Visual Studio 2022 Build Tools, MSVC 19.44.35217 |
| Build tools | CMake 4.1.2 and Ninja |

Install the Visual Studio C++ build tools, CUDA Toolkit, CMake (minimum 3.25),
and Ninja. Make `cmake`, `ninja`, and `nvcc` available on `PATH`, then run:

```powershell
.\build-windows.ps1 -Benchmarks
.\build\cuBitCrack.exe --list-devices
```

The helper selects the x64 Visual Studio environment automatically. It builds
Release executables in `build`, targeting SM 8.9 by default. For a different GPU,
pass its supported CMake CUDA architecture with `-Architecture`. Other GPUs and
operating systems have not been validated for this change.

To disable LTO in a separate build directory:

```powershell
.\build-windows.ps1 -BuildDirectory build-no-lto -DisableCudaLto -Benchmarks
```

The executable uses the static CUDA runtime; a compatible NVIDIA driver is still
required. The original Makefile and Visual Studio project remain available.
This CMake build produces the CUDA backend.

## Implementation

### Native build and link-time optimization

`CMakeLists.txt` gathers the existing CPU and CUDA sources into `bitcrack_core`.
It enables separable CUDA compilation and CMake's native
`INTERPROCEDURAL_OPTIMIZATION` support. For the tested toolchain this emits
`lto_89` device intermediate code and performs device LTO at link time. Host IPO
is enabled by the same CMake property. `BITCRACK_CUDA_LTO=OFF` disables both.

This allows the compiler to optimize device calls across source files. It avoids
manually mixing `-dlto` with incompatible generated architecture flags.

### Compression specialization

`doIteration`, `doIterationWithDouble`, and their entry kernels now take the
compression mode as a template argument. `callKeyFinderKernel` selects one of
the compressed, uncompressed, or combined specializations on the host. Invalid
modes report `cudaErrorInvalidValue`.

Launch code lives in `CudaKeySearchDevice.cu`, where the templates are defined.
The existing `waitForKernel` launch-error check and device synchronization remain
in `cudabridge.cu`. No stream, result-transfer, or synchronization behavior was
changed.

### Bloom-filter regression fix

On the tested 64-bit host, the original code uploaded an eight-byte pointer size
to the four-byte `_BLOOM_FILTER_MASK` constant. A search with 18 synthetic targets
failed with `invalid argument` before scanning. The fix explicitly converts the
mask to a 32-bit value and uploads `sizeof(mask32)`. The 64-bit mask and mode flag
also use their actual value sizes.

The regression case discovers one target per batch and verifies the transition
from more than 16 targets (bloom filter) to 16 or fewer (constant memory).

## Correctness validation

Install the test dependency and run:

```powershell
python -m pip install cryptography
python tools/validate_cuda.py build/cuBitCrack.exe --output verification/correctness.json
```

The test derives synthetic public keys with Python `cryptography`, computes their
addresses independently, invokes the real CUDA CLI, and checks every recovered
scalar and public key. It also rejects duplicate results. Test outputs are
temporary; no wallet data is required.

| Case | Verified results | Result |
| --- | ---: | --- |
| Low scalars, compressed | 7 | Pass |
| Low scalars, uncompressed | 6 | Pass |
| Both compression modes | 4 | Pass |
| Starting at 2^70 | 5 | Pass |
| Carry across 2^64 | 5 | Pass |
| Stride of three | 5 | Pass |
| Bloom filter to constant memory | 18 | Pass |
| **Total** | **50** | **7 cases passed** |

The [machine-readable test results](validation/cuda13-sm89.json) record this run.
These cases use one block, 32 threads, and two points per thread to exercise
batch boundaries quickly. They are targeted regression checks, not an exhaustive
verification of all launch geometries or all pre-existing BitCrack behavior.
The original baseline passed the first six cases and failed the bloom-filter
case; the modified build passed all seven.

## Compiler resource evidence

`cuobjdump --dump-resource-usage` reports the following for the original build
with LTO disabled and the modified build with LTO enabled, both using CUDA 13.0
and SM 8.9:

| Kernel | Original registers / thread | Modified registers / thread | Original / modified stack bytes |
| --- | ---: | ---: | ---: |
| Normal iteration, compressed specialization | 188 | 64 | 288 / 0 |
| Doubling-capable iteration, compressed specialization | 220 | 78 | 336 / 0 |

The original kernel handles all compression modes at runtime. The modified
uncompressed and combined variants use 80 registers for normal iteration and
96 for the doubling-capable iteration, with zero reported stack bytes.

These numbers reflect the combined build and specialization changes. They do
not isolate the effect of each change or establish a percentage speedup.

## Reproduce throughput measurements

The benchmark calls the actual `CudaKeySearchDevice::doStep` loop with one
synthetic compressed target outside the measured interval. It excludes device
initialization and ten warmup iterations, synchronizes each iteration through
the normal code path, and checks the result list and next-key counter. Reported
units are millions of candidate keys per second.

```powershell
python tools/benchmark_cuda.py build/cudaBenchmark.exe --seconds 5 --repeats 3 --configs '66,256,32;264,256,128;264,128,256' --output verification/optimized.json
```

Each configuration is `blocks,threads,points`. Run GPU workloads sequentially
and ensure other GPU compute jobs are idle. Initialization costs are excluded
from throughput but still affect short searches and wall-clock runtime.

For an unchanged-algorithm baseline with the same toolchain, create a separate
worktree and copy only the build harness and benchmark source:

```powershell
git worktree add --detach ..\BitCrack-baseline 6bf8059ef075eb1622298395866b0bd02375e1d9
Copy-Item CMakeLists.txt,build-windows.ps1 ..\BitCrack-baseline\
Copy-Item tools\cuda_benchmark.cpp ..\BitCrack-baseline\tools\
..\BitCrack-baseline\build-windows.ps1 -DisableCudaLto -Benchmarks
python tools/benchmark_cuda.py ../BitCrack-baseline/build/cudaBenchmark.exe --seconds 5 --repeats 3 --configs '66,256,32;264,256,128;264,128,256' --output verification/baseline.json
```

Compare medians at the same launch geometry before attributing changes to the
code. Compare launch tuning separately. Alternate baseline and modified runs
when checking temperature or clock effects.

Initial local sweeps were run while a separate RCKangaroo process was using the
GPU. Those samples are unsuitable for an isolated before/after comparison, so
this update makes no throughput or percentage-speedup claim. An isolated
benchmark remains outstanding. No CUDA Graphs, Tensor Core, or asynchronous
pipeline acceleration is claimed by this change.
