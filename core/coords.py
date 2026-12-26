"""Transformação geométrica exata de coordenadas de caixas de texto (Fase 4 — Etapa 2).

Ordem obrigatória a partir de `(x, y, w, h)` e `TransformPlan`:
1. Subtrair origem do crop: `x -= W * crop_pct`, `y -= H * crop_pct`
2. Aplicar escala: `s = out_width / (W * (1 - 2 * crop_pct))` em `x, y, w, h`
3. Se `hflip` estiver ativo (condicional): `x = out_width - x - w`
4. Grampear (clamp) dentro de `out_width x out_height`.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TransformPlan:
    src_width: int
    src_height: int
    crop_pct: float = 0.0
    hflip: bool = False
    out_width: int = 1080
    out_height: int = 1920

    def scale_factor(self) -> float:
        denom = float(self.src_width) * (1.0 - 2.0 * float(self.crop_pct))
        if denom <= 1e-6:
            raise ValueError(f"crop_pct inválido ({self.crop_pct}) para largura {self.src_width}")
        return float(self.out_width) / denom


@dataclass(frozen=True)
class BBox:
    x: int
    y: int
    w: int
    h: int


def transform_box(
    x: float,
    y: float,
    w: float,
    h: float,
    plan: TransformPlan,
) -> BBox:
    """Transforma `(x, y, w, h)` da origem para o espaço de saída seguindo exatamente os 4 passos."""
    src_w = float(plan.src_width)
    src_h = float(plan.src_height)
    crop = float(plan.crop_pct)
    if crop < 0.0 or crop >= 0.49:
        raise ValueError(f"crop_pct fora do intervalo [0.0, 0.49): {crop}")

    out_w = max(1, int(plan.out_width))
    out_h = max(1, int(plan.out_height))

    # 1) Subtrair origem do crop
    x1 = float(x) - src_w * crop
    y1 = float(y) - src_h * crop

    # 2) Aplicar escala uniforme baseada na largura útil pós-crop
    s = plan.scale_factor()
    x2 = x1 * s
    y2 = y1 * s
    w2 = max(1.0, float(w) * s)
    h2 = max(1.0, float(h) * s)

    # 3) Espelhamento horizontal condicional
    if plan.hflip:
        x2 = float(out_w) - x2 - w2

    # 4) Grampear (clamp) dentro de out_width x out_height preservando interseção válida
    x_left = max(0.0, min(float(out_w), x2))
    y_top = max(0.0, min(float(out_h), y2))
    x_right = max(x_left, min(float(out_w), x2 + w2))
    y_bot = max(y_top, min(float(out_h), y2 + h2))

    ix = int(round(x_left))
    iy = int(round(y_top))
    iw = max(0, int(round(x_right - x_left)))
    ih = max(0, int(round(y_bot - y_top)))

    if ix + iw > out_w:
        iw = max(0, out_w - ix)
    if iy + ih > out_h:
        ih = max(0, out_h - iy)

    return BBox(x=ix, y=iy, w=iw, h=ih)
