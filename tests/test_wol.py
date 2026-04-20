import pytest

from lg_control.wol import build_magic_packet, normalize_mac


def test_normalize_mac_accepts_common_formats():
    cases = [
        "AA:BB:CC:DD:EE:FF",
        "aa-bb-cc-dd-ee-ff",
        "AABBCCDDEEFF",
        "AA:bb-cc-DD:ee-FF",
    ]
    for m in cases:
        assert normalize_mac(m) == "aa:bb:cc:dd:ee:ff"


def test_normalize_mac_rejects_garbage():
    for m in ("", "not-a-mac", "AA:BB:CC:DD:EE", "ZZ:BB:CC:DD:EE:FF"):
        assert normalize_mac(m) == ""


def test_magic_packet_structure():
    pkt = build_magic_packet("AA:BB:CC:DD:EE:FF")
    assert len(pkt) == 6 + 6 * 16
    assert pkt[:6] == b"\xff" * 6
    mac_bytes = bytes.fromhex("aabbccddeeff")
    for i in range(16):
        start = 6 + i * 6
        assert pkt[start:start + 6] == mac_bytes


def test_magic_packet_raises_on_bad_mac():
    with pytest.raises(ValueError):
        build_magic_packet("not-a-mac")
