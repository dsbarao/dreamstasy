import os, subprocess, tempfile, unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Placa(unittest.TestCase):
    """nucleo/placa.sh com computadores de mentira."""
    def ve(self, nvidia=None, amd=None, vendor=None, mem=16000, dxg=False, render=True):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + "/bin"); os.makedirs(d + "/dev/dri")
            for x in ("bash", "cat", "cut", "tr", "uname", "timeout", "awk"):
                os.symlink(next(p for p in (f"/usr/bin/{x}", f"/bin/{x}") if os.path.exists(p)), f"{d}/bin/{x}")
            if render: open(d + "/dev/dri/renderD128", "w").close()
            if dxg: open(d + "/dev/dxg", "w").close()
            if nvidia is not None:
                with open(d + "/bin/nvidia-smi", "w") as f: f.write("#!/bin/bash\ncat <<'E'\n" + nvidia + "\nE\n")
                os.chmod(d + "/bin/nvidia-smi", 0o755)
            if amd or vendor:
                p = d + "/sys/class/drm/card1/device"; os.makedirs(p); chip, vram = amd or ("0x1", 0)
                for n, v in (("vendor", vendor or "0x1002"), ("device", chip), ("mem_info_vram_total", vram)): open(f"{p}/{n}", "w").write(f"{v}\n")
            r = subprocess.run(["/bin/bash", RAIZ + "/nucleo/placa.sh"], env={"DS_RAIZ": d, "PATH": d + "/bin", "DS_MEMORIA": str(mem)}, capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stderr), (0, "")); s = r.stdout.split("\n"); self.assertEqual(len(s), 4); return s[:3]

    def test_nvidia_que_da_conta(self):
        for n, m in (("RTX 2060", 6144), ("RTX 2060 SUPER", 8192), ("RTX 2070 with Max-Q Design", 8192), ("RTX 3060", 12288), ("RTX 3060 Laptop GPU", 6144), ("RTX 4050 Laptop GPU", 6141), ("RTX 4090", 24564), ("RTX 5070 Ti", 16303)):
            self.assertEqual(self.ve(f"NVIDIA GeForce {n}, {m}, 610.43"), ["nvidia", n, ""])
        for n in ("RTX A4000", "TITAN RTX", "RTX 4000 Ada Generation", "RTX PRO 4500 Blackwell"): self.assertEqual(self.ve(f"NVIDIA {n}, 16000, 580.10")[0], "nvidia", n)

    def test_nvidia_abaixo_da_regua(self):
        for n, m in (("GTX 1650", 4096), ("GTX 1660 Ti", 6144), ("GTX 1080 Ti", 11264), ("RTX 3050", 8192), ("RTX 2050", 4096), ("RTX 3060", 4096), ("MX450", 2048), ("RTX A2000", 6138)):
            t, nome, por = self.ve(f"NVIDIA GeForce {n}, {m}, 610.43"); self.assertEqual((t, nome), ("nao", n)); self.assertIn("abaixo", por)

    def test_a_boa_entre_varias(self):
        self.assertEqual(self.ve("NVIDIA GeForce GT 1030, 2048, 610.1\nNVIDIA GeForce RTX 3080, 10240, 610.1")[:2], ["nvidia", "RTX 3080"])

    def test_motivos(self):
        self.assertIn("driver dela é antigo", self.ve("NVIDIA GeForce RTX 3060, 12288, 535.10")[2])
        self.assertIn("sem o programa oficial", self.ve(vendor="0x10de")[2])
        self.assertIn("16 GB", self.ve("NVIDIA GeForce RTX 3060, 12288, 610.1", dxg=True, mem=3900)[2])
        self.assertIn("8 GB", self.ve("NVIDIA GeForce RTX 3060, 12288, 610.1", mem=3900)[2])
        self.assertIn("No Windows", self.ve(dxg=True)[2])
        for x in (self.ve(), self.ve(""), self.ve("Failed to initialize NVML")): self.assertEqual(x[0], "nao"); self.assertTrue(x[2])

    def test_amd(self):
        G = 1 << 30
        for chip, g in (("0x73ff", 8), ("0x747e", 16), ("0x744c", 24), ("0x7550", 16), ("0x731f", 6)): self.assertEqual(self.ve(amd=(chip, g*G - 17000000)), ["amd", f"AMD Radeon de {g} GB", ""])
        for chip, g in (("0x743f", 4), ("0x7340", 8), ("0x1638", 0.5), ("0x73ff", 4)): self.assertEqual(self.ve(amd=(chip, int(g*G)))[0], "nao")
        self.assertEqual(self.ve(amd=("0x747e", 16*G), render=False)[0], "nao")

    def test_nome_estranho_nao_passa_inteiro(self):
        n = self.ve('NVIDIA GeForce RTX 3060 "$(id)`;\\, 12288, 610.1')[1]
        for x in '"$`;\\': self.assertNotIn(x, n)


if __name__ == "__main__":
    unittest.main()
