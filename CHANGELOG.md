# Changelog

## Unreleased - CUDA 13 / Ada update

Based on upstream `brichard19/BitCrack` commit
`6bf8059ef075eb1622298395866b0bd02375e1d9`.

### Build

- Add a CMake/Ninja CUDA build using C++17, separable device compilation, and
  the static CUDA runtime.
- Enable interprocedural optimization, including device LTO, through CMake's
  native IPO support. Add `BITCRACK_CUDA_LTO=OFF` as a fallback.
- Add a Windows build helper that discovers the Visual Studio C++ toolchain,
  defaults to Ada architecture `89`, accepts an architecture override, and
  optionally builds the benchmark executable.

### Performance

- Specialize the search kernels for compressed, uncompressed, and combined
  address modes. Dispatch the selected mode on the host.
- Keep kernel launch code beside the template definitions and preserve the
  existing synchronization and CUDA error checks.
- With CUDA 13.0, SM 8.9, and LTO enabled, the compressed iteration kernel uses
  64 registers per thread versus 188 in the original non-LTO build. This is
  compiler resource evidence, not a measured throughput improvement claim.

### Fixes

- Fix the 32-bit bloom-filter mask upload on 64-bit hosts: copy the value's
  size instead of a pointer's size. Previously, more than 16 targets could fail
  initialization with `invalid argument`.
- Use the value's size for the 64-bit mask and bloom-filter mode uploads too.

### Validation and documentation

- Add seven end-to-end CUDA cases with 50 results verified against Python's
  independent `cryptography` secp256k1 implementation.
- Cover all compression modes, low scalars, a 70-bit starting offset, a carry
  across 64 bits, non-unit stride, and bloom-filter to constant-memory changes.
- Add a benchmark of the actual BitCrack device loop, with initialization and
  warmup excluded, result/counter checks, configuration sweeps, and JSON output.
- Document the tested toolchain, build commands, baseline reproduction, and
  validation limits. Keep local binaries and raw working logs out of Git.

See [the detailed change report](docs/cuda13-ada.md).
