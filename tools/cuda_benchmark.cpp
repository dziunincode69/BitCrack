#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <set>
#include "AddressUtil.h"
#include "CudaKeySearchDevice.h"

int main(int argc, char** argv)
{
    if (argc != 5) {
        std::fprintf(stderr, "Usage: cudaBenchmark blocks threads points seconds\n");
        return 1;
    }
    const int blocks = std::atoi(argv[1]);
    const int threads = std::atoi(argv[2]);
    const int points = std::atoi(argv[3]);
    const double seconds = std::atof(argv[4]);
    if (blocks <= 0 || threads <= 0 || points <= 0 || seconds <= 0) {
        return 1;
    }
    try {
        const secp256k1::uint256 start("400000000000000000");
        // This synthetic target is deliberately outside the measured interval.
        const secp256k1::uint256 targetKey("1000000000000000000000000000000");
        const auto target = secp256k1::multiplyPoint(targetKey, secp256k1::G());
        unsigned int x[8], y[8], hash[5];
        target.x.exportWords(x, 8, secp256k1::uint256::BigEndian);
        target.y.exportWords(y, 8, secp256k1::uint256::BigEndian);
        Hash::hashPublicKeyCompressed(x, y, hash);

        CudaKeySearchDevice device(0, threads, points, blocks);
        device.init(start, PointCompressionType::COMPRESSED, 1);
        device.setTargets(std::set<KeySearchTarget>{KeySearchTarget(hash)});
        constexpr uint64_t warmupSteps = 10;
        for (uint64_t i = 0; i < warmupSteps; ++i) {
            device.doStep();
        }
        uint64_t steps = 0;
        const auto begin = std::chrono::steady_clock::now();
        double elapsed;
        do {
            device.doStep();
            ++steps;
            elapsed = std::chrono::duration<double>(
                std::chrono::steady_clock::now() - begin).count();
        } while (elapsed < seconds);

        const auto expectedNext = start + secp256k1::uint256(
            (steps + warmupSteps) * device.keysPerStep());
        std::vector<KeySearchResult> results;
        if (device.getResults(results) != 0 || !(device.getNextKey() == expectedNext)) {
            std::fprintf(stderr, "Benchmark result/counter validation failed\n");
            return 1;
        }
        std::printf("{\"blocks\":%d,\"threads\":%d,\"points\":%d,"
                    "\"steps\":%llu,\"seconds\":%.6f,\"mkeys_s\":%.3f}\n",
                    blocks, threads, points, static_cast<unsigned long long>(steps),
                    elapsed, steps * static_cast<double>(device.keysPerStep()) / elapsed / 1e6);
        return 0;
    } catch (const KeySearchException& error) {
        std::fprintf(stderr, "%s\n", error.msg.c_str());
        return 1;
    }
}
