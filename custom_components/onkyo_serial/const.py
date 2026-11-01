"""Constants for the Onkyo Serial integration."""

DOMAIN = "onkyo_serial"

CONF_MODEL = "model"
CONF_SOURCES = "sources"
CONF_SOUND_MODES = "sound_modes"
CONF_VOLUME_MAX_RAW = "volume_max_raw"
CONF_VOLUME_ZERO_DB_RAW = "volume_zero_db_raw"

# SLI code -> name. Confirmed on a TX-SR806's display. Other models may differ,
# so these can be edited in the integration's options.
DEFAULT_SOURCES = {
    "10": "DVD",
    "00": "VCR/DVR",
    "01": "CBL/SAT",
    "02": "GAME/TV",
    "03": "AUX",
    "20": "TAPE",
    "22": "PHONO",
    "23": "CD",
    "24": "FM",
    "25": "AM",
    "30": "MULTI CH",
}

# LMD code -> name. Confirmed on a TX-SR806's display. Availability depends on
# the incoming signal. 40 showed Dolby Digital; other formats may report the
# same code. Codes not listed here appear in Home Assistant as the raw code.
DEFAULT_SOUND_MODES = {
    "40": "Dolby Digital",
    "00": "Stereo",
    "01": "Direct",
    "0C": "All Ch Stereo",
    "0D": "Theater-Dimensional",
    "0F": "Mono",
    "11": "Pure Audio",
    "13": "Full Mono",
    "80": "PLII Movie",
    "81": "PLII Music",
    "82": "Neo:6 Cinema",
    "83": "Neo:6 Music",
    "86": "PLII Game",
}

# The raw MVL value at the top of the volume slider. The receiver accepts more,
# so this stops a dragged slider from reaching full volume.
DEFAULT_VOLUME_MAX_RAW = 70

# The raw MVL value the receiver displays as 0 dB. On a TX-SR806, raw 42 displays
# as -40.0.
DEFAULT_VOLUME_ZERO_DB_RAW = 82
