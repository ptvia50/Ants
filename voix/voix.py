"""ANTS – voix de référence de la série (synthèse vocale locale, gratuite).

Ces réglages sont la RÉFÉRENCE pour tous les épisodes : ne pas les changer
d'un épisode à l'autre, sinon les personnages ne sonnent plus pareil.

Moteurs (modèles téléchargés depuis GitHub, licences libres) :
  - Kokoro v1.0 (Apache 2.0), voix ff_siwis ;
  - Piper (MIT), voix fr-siwis-medium (CC BY 4.0) et fr-gilles-low (CC0).

Chaque voix = un moteur + une vitesse + un décalage de hauteur en demi-tons.
Le décalage se fait par rééchantillonnage (asetrate) : il déplace aussi le
timbre, ce qui grossit (valeurs négatives) ou affine (positives) la voix.
Effets en plus : « reverb » (souvenir, voix intérieure).

Usage : python voix.py PERSO "texte" sortie.wav
"""
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np
import soundfile as sf

MODELES = os.environ.get("ANTS_MODELES_VOIX", "/home/user/tts/models")
SR = 48000  # fréquence de sortie de la série

# (moteur, voix, vitesse, demi-tons)
VOIX = {
    "ANTS":       ("kokoro", "ff_siwis",            1.05,  0.0),
    "ZURI":       ("piper",  "fr-siwis-medium",     0.98, -1.5),
    "MIKA":       ("kokoro", "ff_siwis",            1.15,  2.5),
    "GARDIENNE":  ("piper",  "fr-siwis-medium",     0.82, -4.5),
    "NARRATION":  ("piper",  "fr-gilles-low",       1.45,  0.0),
}

_kokoro = None
_piper = {}


def _brut(moteur, voix, vitesse, texte):
    """Renvoie (signal float32 mono, fréquence)."""
    global _kokoro
    if moteur == "kokoro":
        if _kokoro is None:
            from kokoro_onnx import Kokoro
            _kokoro = Kokoro(f"{MODELES}/kokoro-v1.0.onnx", f"{MODELES}/voices-v1.0.bin")
        s, sr = _kokoro.create(texte, voice=voix, speed=vitesse, lang="fr-fr")
        return np.asarray(s, np.float32), sr
    from piper import PiperVoice, SynthesisConfig
    if voix not in _piper:
        _piper[voix] = PiperVoice.load(f"{MODELES}/voice-{voix}/{voix}.onnx")
    v = _piper[voix]
    with tempfile.NamedTemporaryFile(suffix=".wav") as t:
        with wave.open(t.name, "wb") as w:
            v.synthesize_wav(texte, w, syn_config=SynthesisConfig(length_scale=1.0 / vitesse))
        s, sr = sf.read(t.name, dtype="float32")
    return s, sr


def dire(perso, texte, sortie, reverb=False):
    moteur, voix, vitesse, dt = VOIX[perso]
    s, sr = _brut(moteur, voix, vitesse, texte)
    with tempfile.NamedTemporaryFile(suffix=".wav") as t:
        sf.write(t.name, s, sr)
        f = 2 ** (dt / 12.0)
        filtres = [f"asetrate={int(sr * f)}", f"aresample={SR}"]
        if abs(f - 1) > 1e-3:
            filtres.append(f"atempo={1 / f:.5f}")  # garde la durée, change la hauteur
        filtres += ["highpass=f=70", "silenceremove=start_periods=1:start_threshold=-50dB",
                    "areverse", "silenceremove=start_periods=1:start_threshold=-50dB", "areverse"]
        if reverb:
            filtres.append("aecho=0.8:0.7:60|120|190:0.35|0.25|0.15")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", t.name, "-af", ",".join(filtres),
                        "-ac", "1", "-ar", str(SR), sortie], check=True)
    return sf.info(sortie).duration


if __name__ == "__main__":
    print(round(dire(sys.argv[1], sys.argv[2], sys.argv[3]), 2), "s")
