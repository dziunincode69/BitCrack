"""Exercise the CUDA CLI using synthetic keys and an independent secp256k1 implementation."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def target_for(secret, compressed):
    point = ec.derive_private_key(secret, ec.SECP256K1()).public_key()
    encoding = (
        serialization.PublicFormat.CompressedPoint
        if compressed
        else serialization.PublicFormat.UncompressedPoint
    )
    public_key = point.public_bytes(serialization.Encoding.X962, encoding)
    digest = hashlib.new("ripemd160", hashlib.sha256(public_key).digest()).digest()
    payload = b"\x00" + digest
    checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    value = int.from_bytes(payload + checksum, "big")
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    address = ""
    while value:
        value, remainder = divmod(value, 58)
        address = alphabet[remainder] + address
    raw = payload + checksum
    address = "1" * (len(raw) - len(raw.lstrip(b"\x00"))) + address
    return address, secret, public_key.hex()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("executable", type=Path)
    parser.add_argument("--output", type=Path, default=Path("verification/correctness.json"))
    args = parser.parse_args()
    executable = args.executable.resolve()
    high = 1 << 70
    cases = [
        ("low_compressed", 1, 192, 1, "compressed", [(n, True) for n in (1, 2, 63, 64, 65, 191, 192)]),
        ("low_uncompressed", 1, 192, 1, "uncompressed", [(n, False) for n in (1, 31, 64, 65, 128, 192)]),
        ("both", 1, 192, 1, "both", [(31, True), (31, False), (65, True), (192, False)]),
        ("offset_70bit", high, high + 191, 1, "compressed", [(high + n, True) for n in (0, 63, 64, 127, 191)]),
        ("carry_64bit", (1 << 64) - 64, (1 << 64) + 127, 1, "compressed", [((1 << 64) + n, True) for n in (-64, -1, 0, 63, 127)]),
        ("stride_three", high, high + 191 * 3, 3, "both", [(high + n * 3, n % 2 == 0) for n in (0, 63, 64, 127, 191)]),
        ("bloom_to_constant", high, high + 18 * 64 - 1, 1, "compressed", [(high + n * 64, True) for n in range(18)]),
    ]
    records = []
    for name, start, end, stride, mode, secrets in cases:
        expected = {address: (secret, public_key) for address, secret, public_key in (
            target_for(secret, compressed) for secret, compressed in secrets
        )}
        with tempfile.TemporaryDirectory(prefix=name + "-", dir=executable.parent) as temp:
            result_file = Path(temp) / "found.txt"
            command = [
                str(executable), "-d", "0", "-b", "1", "-t", "32", "-p", "2",
                "--compression", mode, "--keyspace", f"{start:x}:{end:x}",
                "--stride", f"{stride:x}", "-o", str(result_file), *expected,
            ]
            result = subprocess.run(command, capture_output=True, text=True, timeout=45)
            found = {}
            for line in result_file.read_text().splitlines() if result_file.exists() else []:
                address, secret, public_key = line.split()
                if address in found:
                    raise AssertionError(f"{name}: duplicate result for {address}")
                found[address] = (int(secret, 16), public_key.lower())
            if result.returncode != 0 or found != expected:
                raise AssertionError(
                    f"{name}: expected {len(expected)} verified results, got {len(found)}\n"
                    f"{result.stdout}\n{result.stderr}"
                )
            records.append({"case": name, "verified_keys": len(found), "passed": True})
            print(f"PASS {name} ({len(found)} independently verified keys)", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    main()
