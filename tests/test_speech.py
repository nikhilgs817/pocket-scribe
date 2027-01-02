"""The packages behind speech to text fit together. Each is fine alone, and a new one can still break the other."""
import wave

from faster_whisper.audio import decode_audio


def test_a_sound_file_can_be_read(tmp_path):
    with wave.open(str(tmp_path / "audio.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\0\0" * 16000)
    assert len(decode_audio(str(tmp_path / "audio.wav"))) == 16000
