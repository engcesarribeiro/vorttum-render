"""VORTTUM (EN-US): Why Does Triangle Math Describe Waves? Rascunho 960x540.
64 quadros animados em Remotion, em 20 partes independentes (cortes só entre falas completas)."""
from pathlib import Path

from explainer import *
import vorttum  # noqa: F401

F = falas_do_roteiro(Path(__file__).parent / "roteiro.md")
VOZ = "en-US-AndrewMultilingualNeural"


class V01a_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+8%"
    ESTILO = "v_remotion"
    FALAS = [F("V01a", k) for k in range(1, 3)]
    CAUDA = 0.45


class V01b_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+8%"
    ESTILO = "v_remotion"
    FALAS = [F("V01b", k) for k in range(1, 2)]
    CAUDA = 0.8


class V02a_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V02a", k) for k in range(1, 4)]
    CAUDA = 0.45


class V02b_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V02b", k) for k in range(1, 3)]
    CAUDA = 0.8


class V03a_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V03a", k) for k in range(1, 3)]
    CAUDA = 0.45


class V03b_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V03b", k) for k in range(1, 3)]
    CAUDA = 0.8


class V04a_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V04a", k) for k in range(1, 4)]
    CAUDA = 0.45


class V04b_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V04b", k) for k in range(1, 3)]
    CAUDA = 0.8


class V05a_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V05a", k) for k in range(1, 3)]
    CAUDA = 0.45


class V05b_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V05b", k) for k in range(1, 3)]
    CAUDA = 0.8


class V06a_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V06a", k) for k in range(1, 3)]
    CAUDA = 0.45


class V06b_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V06b", k) for k in range(1, 3)]
    CAUDA = 0.8


class V07a_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V07a", k) for k in range(1, 3)]
    CAUDA = 0.45


class V07b_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V07b", k) for k in range(1, 4)]
    CAUDA = 0.8


class V08a_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V08a", k) for k in range(1, 4)]
    CAUDA = 0.45


class V08b_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V08b", k) for k in range(1, 3)]
    CAUDA = 0.8


class V09a_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V09a", k) for k in range(1, 4)]
    CAUDA = 0.45


class V09b_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V09b", k) for k in range(1, 3)]
    CAUDA = 0.8


class V10a_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V10a", k) for k in range(1, 3)]
    CAUDA = 0.45


class V10b_Parte(RemotionScene):
    VOICE = VOZ
    RATE = "+5%"
    ESTILO = "v_remotion"
    FALAS = [F("V10b", k) for k in range(1, 4)]
    CAUDA = 0.8
