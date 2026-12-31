"""Ölçümleri standartlarla karşılaştırır. Risk kararını yalnızca bu modül verir."""
import math
from dataclasses import dataclass

from .standartlar import Sinir

YUKSEK, ORTA, UYGUN = 1, 2, 3
RISK_ADI = {
    YUKSEK: "Yüksek (1)",
    ORTA: "Orta (2)",
    UYGUN: "Uygun (3)",
    None: "Değerlendirilemedi",
}


def derece(deger: float) -> str:
    return f"{deger:g}°"


@dataclass(frozen=True)
class Olcum:
    ad: str
    deger: str
    risk: int | None  # None: ölçüm eksik ya da geçersiz
    aciklama: str = ""
    oneri: str = ""


@dataclass(frozen=True)
class TekrarSonucu:
    set_no: object
    tekrar_no: object
    olcumler: list[Olcum]

    @property
    def risk(self) -> int | None:
        """En kötü ölçümün riski. Sapma yoksa ama ölçüm eksikse 'Uygun' denmez."""
        riskler = [o.risk for o in self.olcumler]
        sapmalar = [r for r in riskler if r in (YUKSEK, ORTA)]
        if sapmalar:
            return min(sapmalar)
        return None if None in riskler or not riskler else UYGUN


def _sayi_mi(deger) -> bool:
    if not isinstance(deger, (int, float)) or isinstance(deger, bool):
        return False
    try:
        return math.isfinite(deger)
    except OverflowError:  # Yüzlerce haneli tam sayı
        return False


def olcum_degerlendir(deger, sinir: Sinir) -> Olcum:
    if deger is None:
        return Olcum(sinir.ad, "—", None, f"{sinir.ad} ölçülmemiş", "Eksik ölçümü tamamla")
    if not _sayi_mi(deger):
        return Olcum(sinir.ad, "?", None, f"{sinir.ad} sayı değil: {str(deger)[:20]!r}", "Ölçüm verisini kontrol et")

    metin = derece(deger)
    if not sinir.gecerli_alt <= deger <= sinir.gecerli_ust:
        aralik = f"{derece(sinir.gecerli_alt)} ile {derece(sinir.gecerli_ust)} arası"
        return Olcum(sinir.ad, metin, None, f"{sinir.ad} geçersiz: {metin} (geçerli: {aralik})", "Ölçümü tekrarla")
    if sinir.ust is not None and deger > sinir.ust:
        risk = YUKSEK if sinir.yuksek is not None and deger >= sinir.yuksek else ORTA
        return Olcum(sinir.ad, metin, risk, f"(!) {sinir.ad}: {metin} (Std: ≤{derece(sinir.ust)})", sinir.oneri_ust)
    if sinir.alt is not None and deger < sinir.alt:
        return Olcum(sinir.ad, metin, ORTA, f"(!) {sinir.ad}: {metin} (Std: ≥{derece(sinir.alt)})", sinir.oneri_alt)
    return Olcum(sinir.ad, metin, UYGUN)


def tekrar_analiz_et(tekrar: dict, sinirlar: list[Sinir]) -> TekrarSonucu:
    """Tek bir tekrarı biyomekanik standartlarla karşılaştırır."""
    return TekrarSonucu(
        tekrar.get("set"),
        tekrar.get("tekrar"),
        [olcum_degerlendir(tekrar.get(s.alan), s) for s in sinirlar],
    )
