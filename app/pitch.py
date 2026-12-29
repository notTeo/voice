"""Checks whether a question rises at the end, and raises it when it does not. Also speeds speech up."""
import numpy as np
import parselmouth
from parselmouth.praat import call

LOWEST, HIGHEST = 65, 400  # Hz


def curve(audio, rate):
    """Times and semitones around the speaker's middle pitch, or None if there is too little voice."""
    sound = parselmouth.Sound(audio.astype(np.float64), rate)
    track = sound.to_pitch_ac(0.01, LOWEST, 15, False, 0.03, 0.4, 0.01, 0.35, 0.14, HIGHEST)
    hz, times = track.selected_array["frequency"], track.xs()
    times, hz = times[hz > 0], hz[hz > 0]
    if len(hz) < 15:
        return None
    middle = np.median(hz)
    return times, 12 * np.log2(hz / middle), middle


def rise(audio, rate):
    """Semitones the last syllable climbs above what comes just before it."""
    found = curve(audio, rate)
    if found is None:
        return -99.0
    times, tones, _ = found
    split = times[-1] - 0.25
    tail, before = tones[times > split], tones[(times <= split) & (times > split - 0.5)]
    if len(tail) < 6 or len(before) < 6:
        return -99.0
    return float(np.sort(tail)[-4] - np.median(before))


def faster(audio, rate, times):
    """The same speech in less time, at the same pitch."""
    sound = parselmouth.Sound(audio.astype(np.float64), rate)
    return call(sound, "Lengthen (overlap-add)", LOWEST, HIGHEST, 1 / times).values[0].astype(np.float32)


def raise_ending(audio, rate, height=6.0):
    """Lifts the end, then lets it drop a little, as Greek yes/no questions do."""
    found = curve(audio, rate)
    if found is None:
        return audio
    times, tones, middle = found
    end, start = times[-1], max(times[-1] - 0.30, times[0])
    before = tones[(times <= start) & (times > start - 0.4)]
    base = float(np.median(before)) if len(before) else 0.0
    target = np.interp(times, [start, start + (end - start) * 0.65, end], [base, base + height, base + height - 2])
    tones = np.where(times > start, np.minimum(np.maximum(target, tones), tones + 12), tones)

    manipulation = call(parselmouth.Sound(audio.astype(np.float64), rate), "To Manipulation", 0.01, LOWEST, HIGHEST)
    tier = call(manipulation, "Extract pitch tier")
    call(tier, "Remove points between", 0, len(audio) / rate)
    for time, tone in zip(times, tones):
        call(tier, "Add point", float(time), float(middle * 2 ** (tone / 12)))
    call([tier, manipulation], "Replace pitch tier")
    return call(manipulation, "Get resynthesis (overlap-add)").values[0].astype(np.float32)[:len(audio)]
