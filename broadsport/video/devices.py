"""Lista o hardware para o ecrã de configuração: placas de rede, de som, DeckLink e fontes NDI.

Lista o hardware disponível para o ecrã de configuração: placas de rede,
placas de som, placas DeckLink e fontes NDI. Cada função nunca lança erro:
devolve lista vazia e uma mensagem se algo não estiver instalado."""

from __future__ import annotations

import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)


@dataclass
class NetInterface:
    name: str           # nome legível (ex.: "Ethernet 2")
    ips: list[str]
    mac: str
    up: bool

    def label(self) -> str:
        ip = ", ".join(self.ips) or "sem IP"
        return f"{self.name}  —  {ip}"


def network_interfaces() -> list[NetInterface]:
    from PySide6.QtNetwork import QAbstractSocket, QNetworkInterface

    out = []
    for itf in QNetworkInterface.allInterfaces():
        if itf.type() == QNetworkInterface.InterfaceType.Loopback:
            continue
        ips = [e.ip().toString() for e in itf.addressEntries()
               if e.ip().protocol() == QAbstractSocket.NetworkLayerProtocol.IPv4Protocol]
        up = bool(itf.flags() & QNetworkInterface.InterfaceFlag.IsUp)
        out.append(NetInterface(itf.humanReadableName(), ips, itf.hardwareAddress(), up))
    out.sort(key=lambda n: (not n.up, not n.ips, n.name))
    return out


def audio_devices() -> tuple[list[dict], str]:
    """Placas de som (via PortAudio/sounddevice). Devolve (lista, aviso)."""
    try:
        import sounddevice as sd
    except Exception as exc:  # PortAudio em falta
        return [], f"Não foi possível listar placas de som ({exc})."
    try:
        apis = sd.query_hostapis()
        out = []
        for i, d in enumerate(sd.query_devices()):
            out.append({
                "index": i,
                "name": d["name"],
                "host_api": apis[d["hostapi"]]["name"],
                "inputs": d["max_input_channels"],
                "outputs": d["max_output_channels"],
            })
        return out, ""
    except Exception as exc:
        return [], str(exc)


def ndi_sources(timeout_ms: int = 1500) -> tuple[list[str], str]:
    try:
        from . import ndi
        return ndi.list_sources(timeout_ms), ""
    except Exception as exc:
        return [], str(exc)


def decklink_devices() -> tuple[list[dict], str]:
    try:
        from . import decklink
        return decklink.list_devices(), ""
    except Exception as exc:
        return [], str(exc)
