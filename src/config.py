from dataclasses import dataclass
from pathlib import Path
import configparser


@dataclass(frozen=True)
class GBNConfig:
    udp_port: int = 48888
    data_size: int = 1024
    error_rate: int = 0
    lost_rate: int = 0
    window_size: int = 4
    init_seq_no: int = 1
    seq_bits: int = 16
    timeout_ms: int = 500
    random_seed: int | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.udp_port <= 65535:
            raise ValueError("UDPPort must be between 1 and 65535")
        if not 1 <= self.data_size <= 4096:
            raise ValueError("DataSize must be between 1 and 4096 bytes")
        if not 0 <= self.error_rate <= 100:
            raise ValueError("ErrorRate must be between 0 and 100")
        if not 0 <= self.lost_rate <= 100:
            raise ValueError("LostRate must be between 0 and 100")
        if not 1 <= self.seq_bits <= 32:
            raise ValueError("SeqBits must be between 1 and 32")
        if not 0 <= self.init_seq_no < self.seq_mod:
            raise ValueError("InitSeqNo must fit in the configured sequence space")
        if not 1 <= self.window_size < self.seq_mod:
            raise ValueError("SWSize must be at least 1 and smaller than the sequence space")
        if self.timeout_ms <= 0:
            raise ValueError("Timeout must be greater than 0 milliseconds")

    @property
    def seq_mod(self) -> int:
        return 1 << self.seq_bits


def load_config(path: str | Path) -> GBNConfig:
    parser = configparser.ConfigParser()
    try:
        parser.read(Path(path), encoding="utf-8")
    except configparser.MissingSectionHeaderError:
        text = Path(path).read_text(encoding="utf-8")
        parser.read_string("[GBN]\n" + text)
    section = parser["GBN"] if parser.has_section("GBN") else parser["DEFAULT"]

    def get(name: str, default: str) -> str:
        return section.get(name, fallback=default)

    return GBNConfig(
        udp_port=int(get("UDPPort", "48888")),
        data_size=int(get("DataSize", "1024")),
        error_rate=int(get("ErrorRate", "0")),
        lost_rate=int(get("LostRate", "0")),
        window_size=int(get("SWSize", "4")),
        init_seq_no=int(get("InitSeqNo", "1")),
        seq_bits=int(get("SeqBits", "16")),
        timeout_ms=int(get("Timeout", "500")),
        random_seed=int(get("RandomSeed", "12345")),
    )
