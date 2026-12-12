"""Una captura en el sitio del plugin."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from nexus5.adaptadores.juego.contrato import Config
from nexus5.lab.en_vivo import Captura, main


def linea(i: int) -> str:
    return (
        f"lab:NexusLab|contrato:lab-1|sesion:s|seq:{i}|llave:1|rv:323219|v:20.0|acel:0.0|long:144.2"
        f"|lim_via:20.2|l1_t:2|l1_v:9.0|l1_d:{600 - 2 * i:.1f}|c_ThrottleAndBrake:0.0|c_Otro:1.0"
        f"|simt:{i / 10}"
    )


@pytest.fixture
def captura(tmp_path: Path) -> Path:
    f = tmp_path / "c.jsonl"
    apuntes = [{"tipo": "saludo"}, *({"tipo": "ciclo", "linea": linea(i)} for i in range(1, 250))]
    apuntes.insert(3, {"tipo": "ciclo", "linea": "a medias"})
    f.write_text("\n".join(json.dumps(a) for a in apuntes), encoding="utf-8")
    return f


def test_sin_configurar_solo_da_lo_comun(captura: Path) -> None:
    c = Captura(captura)
    antes = c.ciclo()
    assert antes is not None
    assert (antes.gen, antes.mandos, antes.carteles) == (0, {}, ())
    assert antes.rv == "323219"
    c.configurar(Config("s", 1, ("ThrottleAndBrake",)))
    despues = c.ciclo()
    assert despues is not None
    assert (despues.gen, despues.mandos) == (1, {"ThrottleAndBrake": 0.0})
    assert len(despues.carteles) == 1


def test_una_sesion_se_puede_repetir(
    captura: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("NEXUS5_DATOS", str(tmp_path / "datos"))
    main(["class323", str(captura)])
    primera = capsys.readouterr().out
    assert "V5 frenaría: cartel de 20 mph" in primera
    assert "249 ciclos" in primera
    (sesion,) = (tmp_path / "datos" / "ensayos" / "sesiones").iterdir()
    main(["class323", str(sesion)])
    assert capsys.readouterr().out == primera
