cmake_minimum_required(VERSION 3.25)
project(BitCrack LANGUAGES CXX CUDA)

find_package(CUDAToolkit REQUIRED)
option(BITCRACK_CUDA_LTO "Optimize device calls across CUDA translation units" ON)

add_library(bitcrack_core STATIC
    AddressUtil/Base58.cpp
    AddressUtil/hash.cpp
    CmdParse/CmdParse.cpp
    CryptoUtil/hash.cpp
    CryptoUtil/ripemd160.cpp
    CryptoUtil/Rng.cpp
    CryptoUtil/sha256.cpp
    CudaKeySearchDevice/CudaAtomicList.cu
    CudaKeySearchDevice/CudaDeviceKeys.cu
    CudaKeySearchDevice/CudaHashLookup.cu
    CudaKeySearchDevice/CudaKeySearchDevice.cpp
    CudaKeySearchDevice/CudaKeySearchDevice.cu
    CudaKeySearchDevice/cudabridge.cu
    cudaUtil/cudaUtil.cpp
    KeyFinderLib/KeyFinder.cpp
    Logger/Logger.cpp
    secp256k1lib/secp256k1.cpp
    util/util.cpp
)
target_include_directories(bitcrack_core PUBLIC
    AddressUtil CmdParse CryptoUtil CudaKeySearchDevice cudaMath cudaUtil
    KeyFinderLib Logger secp256k1lib util
)
target_compile_features(bitcrack_core PUBLIC cxx_std_17 cuda_std_17)
target_compile_definitions(bitcrack_core PUBLIC BUILD_CUDA)
target_link_libraries(bitcrack_core PUBLIC CUDA::cudart_static)
set_target_properties(bitcrack_core PROPERTIES
    CUDA_SEPARABLE_COMPILATION ON
    CUDA_RUNTIME_LIBRARY Static
)

add_executable(cuBitCrack
    KeyFinder/main.cpp
    KeyFinder/ConfigFile.cpp
    KeyFinder/DeviceManager.cpp
)
target_link_libraries(cuBitCrack PRIVATE bitcrack_core)
set_target_properties(cuBitCrack PROPERTIES
    CUDA_SEPARABLE_COMPILATION ON
    CUDA_RUNTIME_LIBRARY Static
)

add_executable(cudaBenchmark EXCLUDE_FROM_ALL tools/cuda_benchmark.cpp)
target_link_libraries(cudaBenchmark PRIVATE bitcrack_core)
set_target_properties(cudaBenchmark PROPERTIES
    CUDA_SEPARABLE_COMPILATION ON
    CUDA_RUNTIME_LIBRARY Static
)

if(BITCRACK_CUDA_LTO)
    set_property(TARGET bitcrack_core cuBitCrack cudaBenchmark
        PROPERTY INTERPROCEDURAL_OPTIMIZATION TRUE)
endif()
if(MSVC)
    target_compile_definitions(bitcrack_core PUBLIC _CRT_SECURE_NO_WARNINGS NOMINMAX)
    target_link_libraries(bitcrack_core PUBLIC bcrypt shlwapi)
endif()
