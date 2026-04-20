from lg_control.config import is_valid_private_ip


def test_accepts_common_private_ranges():
    for ip in ("10.0.0.1", "192.168.1.42", "172.16.5.5", "172.31.0.1",
               "169.254.1.1"):
        assert is_valid_private_ip(ip), ip


def test_rejects_public_ips():
    for ip in ("8.8.8.8", "1.1.1.1", "172.15.0.1", "172.32.0.1", "11.0.0.1"):
        assert not is_valid_private_ip(ip), ip


def test_rejects_garbage():
    for bad in ("", "not.an.ip", "192.168.1", "999.999.999.999",
                "192.168.1.300", "192.168.1.1.1"):
        assert not is_valid_private_ip(bad), bad
