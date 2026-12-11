"""Audio: generated WAV assets loaded through Panda3D's audio system.

Every sound and both music loops were produced by tools/make_audio.py, so the
game has no third-party audio.  If the machine has no working audio device the
manager simply goes quiet instead of crashing.
"""

import os

from panda3d.core import Filename

import settings

SFX_NAMES = [
    "ui_click", "ui_hover", "coin", "catch", "feed", "grow",
    "mission", "victory", "error","bubble", "countdown",
    "unlock", "bubbles_loop", "intro_sting",
    "water_aerator", "whoosh", "glass_ripple", "pump_whirr", "fish_splash",
]

MUSIC = {
    "menu": "music_menu",
    "game": "music_game",
    # There is one ambient loop on disk; keep the old quality keys as aliases
    # instead of pointing at files that do not exist.
    "ambient": "music_ambient",
    "ambient_low": "music_ambient",
    "ambient_medium": "music_ambient",
    "ambient_high": "music_ambient",
    "ambient_ultra": "music_ambient",
}


class AudioManager:
    def __init__(self, game, music_volume=0.55, sfx_volume=0.8):
        self.game = game
        self.sfx = {}
        self.music = None
        self.current_music = None
        self.music_volume = music_volume
        self.sfx_volume = sfx_volume
        self.enabled = True
        # 0..1 multiplier applied on top of music_volume while a track fades
        # in.  1.0 means "no fade in progress".
        self._fade = 1.0
        self._fade_time = 0.0
        self._load_sfx()

    # ------------------------------------------------------------------
    def _load_sfx(self):
        for name in SFX_NAMES:
            path = os.path.join(settings.SOUND_DIR, name + ".wav")
            if not os.path.exists(path):
                # a missing asset must never make Panda's loader shout at us
                self.sfx[name] = None
                continue
            try:
                sound = self.game.loader.loadSfx(Filename.fromOsSpecific(path))
            except Exception:
                sound = None
            if sound is not None:
                sound.setVolume(self.sfx_volume)
            self.sfx[name] = sound
        if all(s is None for s in self.sfx.values()):
            self.enabled = False

    def get(self, name):
        return self.sfx.get(name)

    def play(self, name, pid=None):
        sound = self.sfx.get(name)
        if sound is None:
            return
        if self.sfx_volume <= 0.0:
            # A muted SFX bus gets nothing at all: silence is not "the same
            # sound at volume zero", it is no playback (and no device wake).
            return
        try:
            sound.setVolume(self.sfx_volume if pid is None else self.sfx_volume * 0.9)
            if pid == 1:
                sound.setBalance(-0.55)
            elif pid == 2:
                sound.setBalance(0.55)
            else:
                sound.setBalance(0.0)
            sound.play()
        except Exception:
            pass

    def stop(self, name):
        """Stop a one-shot (the intro sting, when the intro is skipped)."""
        sound = self.sfx.get(name)
        if sound is None:
            return
        try:
            sound.stop()
        except Exception:
            pass

    # ------------------------------------------------------------------
    def play_music(self, key, quality=None, fade=0.0):
        name = MUSIC.get(key)
        if name is None or name == self.current_music:
            return
        self.stop_music()
        path = os.path.join(settings.SOUND_DIR, name + ".wav")
        if not os.path.exists(path):
            return
        try:
            music = self.game.loader.loadSfx(Filename.fromOsSpecific(path))
        except Exception:
            music = None
        if music is None:
            return
        music.setLoop(True)
        self._fade = 0.0 if fade > 0.0 else 1.0
        self._fade_time = max(0.0, fade)
        music.setVolume(self.music_volume * self._fade)
        music.play()
        self.music = music
        self.current_music = name

    def update(self, dt):
        """Advance a music fade-in.  Called once per frame by the game."""
        if self.music is None or self._fade >= 1.0:
            return
        if self._fade_time <= 0.0:
            self._fade = 1.0
        else:
            self._fade = min(1.0, self._fade + dt / self._fade_time)
        try:
            self.music.setVolume(self.music_volume * self._fade)
        except Exception:
            pass

    def stop_music(self):
        if self.music is not None:
            try:
                self.music.stop()
            except Exception:
                pass
        self.music = None
        self.current_music = None
        self._fade = 1.0

    def set_volumes(self, music_volume=None, sfx_volume=None):
        if music_volume is not None:
            self.music_volume = max(0.0, min(1.0, music_volume))
            if self.music is not None:
                self.music.setVolume(self.music_volume * self._fade)
        if sfx_volume is not None:
            self.sfx_volume = max(0.0, min(1.0, sfx_volume))
            for sound in self.sfx.values():
                if sound is not None:
                    sound.setVolume(self.sfx_volume)

    def shutdown(self):
        self.stop_music()
