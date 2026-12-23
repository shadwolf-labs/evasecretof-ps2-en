"""Which game this project is (Secret of Evangelion, CyberFront 2006, SLPM-66569, a DVD): the one place that
names the original disc."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISO_NAME = "Secret of Evangelion (Japan).iso"
# Redump SLPM-66569 (= SLPM-55084, same image): CRC32 2D652E24, DVD-5, 2048-byte sectors
ORIGINAL = os.path.join(ROOT, ISO_NAME)
TEST = os.path.join(ROOT, "test_j.iso")    # the one test disc, rebuilt in place
BOOT = "SLPM_665.69"


def local_path(name, root=ROOT):
    """The extracted copy of a disc file in work/disc ("SLPM_665.69" ...) or of a DATA.BIN file in work/data
    (path as in DATA.BIN, e.g. "SCRIPT/SOE.G2")."""
    if name.upper() in (BOOT, "SYSTEM.CNF"):
        return os.path.join(root, "work", "disc", name)
    return os.path.join(root, "work", "data", *name.split("/"))
