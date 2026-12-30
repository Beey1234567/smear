"""More seeds for the search with damaged files: gap_seeds.py SEEDS_DIR
Small files in which the decoder must make frames up without any damage: SILK at 6 kbit/s constant, changes of bandwidth, channels
and mode, and 16 s with silences in hybrid and CELT mode, which are long enough for several blocks."""
import ctypes, random, sys
import numpy as np
from silk_search import RATE, SOUNDS, library, ogg, sound

out = sys.argv[1]
lib = library()
PLANS = [  # name, seconds, ms, channels, application, rate, bandwidth, signal, variable, silences, restless
    ("constant", 3, 20, 1, 2048, 6000, 1101, 3001, 0, 0, False), ("constant10", 2, 10, 2, 2048, 8000, 1103, 3001, 0, 0, False), ("constant60", 3, 60, 1, 2048, 7000, 1102, 3001, 0, 0, False),
    ("restless", 3, 20, 2, 2048, 12000, 1101, 3001, 1, 0, True), ("restless10", 3, 10, 1, 2048, 9000, 1103, 3001, 0, 0, True), ("restless40", 4, 40, 1, 2048, 10000, 1103, 3001, 1, 1, True),
    ("silences", 16, 20, 1, 2048, 24000, 1105, 3001, 1, 1, False), ("silences10", 16, 10, 2, 2049, 32000, 1105, 3002, 1, 1, False), ("silences60", 16, 60, 1, 2048, 24000, 1104, 3001, 1, 1, False)]
for number, (name, seconds, ms, channels, app, rate, band, signal, variable, silences, restless) in enumerate(PLANS):
    rng = random.Random(number)
    size = RATE * ms // 1000
    n = size * (seconds * 1000 // ms)
    on = np.arange(n) // (RATE // 2) % 8 < 2 if silences else np.ones(n, bool)
    pcm = np.stack([(sound(SOUNDS[number % len(SOUNDS)], rng, n) * on).astype("<i2") for _ in range(channels)], 1).tobytes()
    enc = lib.opus_encoder_create(RATE, channels, app, ctypes.byref(ctypes.c_int()))
    for key, value in ((4002, rate), (4008, band), (4024, signal), (4006, variable), (4016, silences)):
        assert lib.opus_encoder_ctl(ctypes.c_void_p(enc), key, value) == 0
    buf, packets = ctypes.create_string_buffer(4000), []
    for at in range(0, n, size):
        if restless and at // size % (300 // ms) == 0:
            for key, value in ((4002, rng.randrange(6, 40) * 1000), (4008, rng.choice([1101, 1102, 1103, 1105])), (4022, rng.choice([-1000, 1, channels]))):
                assert lib.opus_encoder_ctl(ctypes.c_void_p(enc), key, value) == 0
        got = lib.opus_encode(enc, pcm[at * 2 * channels:(at + size) * 2 * channels], size, buf, 4000)
        packets.append(buf.raw[:got])
    data = ogg(packets, channels, size)
    open(f"{out}/gaps_{name}.opus", "wb").write(data)
    print(name, len(data), "bytes,", len(packets), "packets,", sum(len(p) <= 2 for p in packets), "of one byte or empty")
