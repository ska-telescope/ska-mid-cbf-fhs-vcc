from enum import Enum, IntEnum


class VCCBandGroup(Enum):
    B123 = "b123"
    B45A = "b45a"
    B5B = "b5b"


class FrequencyBandEnum(IntEnum):
    _1 = 1
    _2 = 2
    _3 = 3
    _4 = 4
    _5A = 5
    _5B = 6


def freq_band_dict():
    band_map = {
        "1": FrequencyBandEnum(1),
        "2": FrequencyBandEnum(2),
        "3": FrequencyBandEnum(3),
        "4": FrequencyBandEnum(4),
        "5a": FrequencyBandEnum(5),
        "5b": FrequencyBandEnum(6),
    }
    return band_map
