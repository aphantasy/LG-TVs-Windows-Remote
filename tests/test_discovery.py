from lg_control import discovery


def test_parse_ssdp_headers_basic():
    data = (
        b"HTTP/1.1 200 OK\r\n"
        b"CACHE-CONTROL: max-age=1800\r\n"
        b"LOCATION: http://192.168.1.10:1061/\r\n"
        b"ST: urn:lge-com:service:webos-second-screen:1\r\n"
        b"USN: uuid:abcd\r\n\r\n"
    )
    h = discovery._parse_ssdp_headers(data)
    assert h["ST"] == "urn:lge-com:service:webos-second-screen:1"
    assert h["LOCATION"] == "http://192.168.1.10:1061/"


