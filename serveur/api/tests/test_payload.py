from app.payload import decode_uplink, encode_limits, encode_rhythm


def test_trame_6_octets():
    d = decode_uplink(bytes([1, 36, 34, 39, 0b0101, (2 << 4) | 12]))
    assert (d.msg_type, d.hr_mean, d.hr_min, d.hr_max) == ("evenement", 36, 34, 39)
    assert d.state == "fc_basse" and d.irregular and not d.pause
    assert (d.thr_version, d.quality) == (2, 12)


def test_pas_de_signal_sans_valeurs():
    d = decode_uplink(bytes([0, 0, 0, 0, 3, 0x10]))
    assert d.state == "pas_de_signal" and d.hr_mean is None


def test_ancien_format_3_octets():
    assert decode_uplink(bytes([78, 0, 1])).state == "normal"
    assert decode_uplink(bytes([38, 1, 1])).state == "fc_basse"
    assert decode_uplink(bytes([169, 1, 1])).state == "fc_haute"


def test_descente():
    assert encode_limits(45, 120) == bytes([45, 120])
    assert encode_rhythm(5, 120) == bytes([5, 12])
