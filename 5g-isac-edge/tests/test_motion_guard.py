"""Compile the pure motion guard on the host; never run or upload firmware."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class MotionGuardTests(unittest.TestCase):
    def test_motion_requires_connection_permission_fresh_command_and_clear_sensor(self):
        compiler = shutil.which("g++")
        if compiler is None:
            self.skipTest("g++ is required for the native motion guard contract")

        include_dir = Path(__file__).resolve().parents[1] / "agv_firmware" / "include"
        source = r"""
#include <cassert>
#include <cstdint>
#include <limits>
#include "motion_guard.h"

int main() {
    using motion_guard::may_move;
    static_assert(motion_guard::kCommandTimeoutMs == 1000UL,
                  "The command freshness limit must be 1000 ms");

    assert(may_move(true, true, 0UL, 30.0f));
    assert(may_move(true, true, 1000UL, 30.0f));
    assert(!may_move(true, true, 1001UL, 30.0f));
    assert(!may_move(false, true, 0UL, 30.0f));
    assert(!may_move(true, false, 0UL, 30.0f));
    assert(!may_move(false, false, 0UL, 30.0f));

    assert(!may_move(true, true, 0UL, 0.0f));
    assert(!may_move(true, true, 0UL, -1.0f));
    assert(!may_move(true, true, 0UL, 10.0f));
    assert(!may_move(true, true, 0UL, 20.0f));
    assert(may_move(true, true, 0UL, 20.01f));
    assert(!may_move(true, true, 0UL, std::numeric_limits<float>::quiet_NaN()));
    assert(!may_move(true, true, 0UL, std::numeric_limits<float>::infinity()));
    assert(!may_move(true, true, 0UL, -std::numeric_limits<float>::infinity()));

    // The caller computes elapsed time in its 32-bit clock domain before
    // passing age_ms, regardless of the host's unsigned long width.
    const std::uint32_t now = 10U;
    const std::uint32_t recent = std::numeric_limits<std::uint32_t>::max() - 9U;
    const std::uint32_t recent_age = static_cast<std::uint32_t>(now - recent);
    assert(recent_age == 20U);
    assert(may_move(true, true, recent_age, 30.0f));
    const std::uint32_t stale = std::numeric_limits<std::uint32_t>::max() - 999U;
    const std::uint32_t stale_age = static_cast<std::uint32_t>(now - stale);
    assert(stale_age == 1010U);
    assert(!may_move(true, true, stale_age, 30.0f));
}
"""
        with tempfile.TemporaryDirectory(prefix="motion-guard-contract-") as temp_dir:
            directory = Path(temp_dir)
            source_path = directory / "motion_guard_contract.cpp"
            binary_path = directory / "motion_guard_contract.exe"
            source_path.write_text(source, encoding="utf-8")
            compilation = subprocess.run(
                [
                    compiler, "-std=c++11", "-Wall", "-Wextra", "-Werror", "-pedantic",
                    "-I", str(include_dir), str(source_path), "-o", str(binary_path),
                ],
                capture_output=True, text=True, timeout=30, check=False,
            )
            self.assertEqual(
                compilation.returncode, 0,
                f"Motion guard contract did not compile:\n{compilation.stdout}{compilation.stderr}",
            )
            execution = subprocess.run(
                [str(binary_path)], capture_output=True, text=True, timeout=10, check=False,
            )
            self.assertEqual(
                execution.returncode, 0,
                f"Motion guard contract failed:\n{execution.stdout}{execution.stderr}",
            )


if __name__ == "__main__":
    unittest.main()
