#!/usr/bin/env python3
"""Attach the existing CPU sampler to a generated RAM-only project and run tests."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("package", type=Path)
    parser.add_argument("--release", type=int, required=True)
    parser.add_argument("--repo", type=Path, default=Path("."))
    args = parser.parse_args()
    base = args.repo / "multiversion/experimental/cpu"
    ram = args.package / "MemoryUsageTitle.java"
    cpu = args.package / "ClientCpuUsage.java"
    original = ram.read_text()
    old = "return formatUsage(Math.max(0L, runtime.totalMemory() - runtime.freeMemory()), runtime.maxMemory());"
    new = 'return formatUsage(Math.max(0L, runtime.totalMemory() - runtime.freeMemory()), runtime.maxMemory()) + " | " + ClientCpuUsage.getUsageString();'
    assert original.count(old) == 1
    assert not cpu.exists()
    shutil.copyfile(base / "ClientCpuUsage.java", cpu)
    ram.write_text(original.replace(old, new))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        test = tmp / "TitleIntegrationTest.java"
        test.write_text("""import net.pitan76.memoryusagetitle.MemoryUsageTitle;
public class TitleIntegrationTest {
    public static void main(String[] args) {
        String title = MemoryUsageTitle.getUsageString();
        if (!title.matches("RAM: .* \\\\| CPU: (N/A|[0-9]+\\\\.[0-9]%)")) throw new AssertionError(title);
        System.out.println("Combined RAM/CPU format verified: " + title);
    }
}
""")
        subprocess.run(["javac", "--release", str(args.release), "-d", str(tmp),
                        str(ram), str(cpu), str(args.repo/"multiversion/tests/HeapDisplayTest.java"),
                        str(base/"ClientCpuUsageTest.java"), str(test)], check=True)
        for cls in ("HeapDisplayTest", "net.pitan76.memoryusagetitle.ClientCpuUsageTest", "TitleIntegrationTest"):
            subprocess.run(["java", "-cp", str(tmp), cls], check=True)

if __name__ == "__main__":
    main()
