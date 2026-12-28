"""Canonical registry for the eight IoT reading-station layers."""

from __future__ import annotations

from types import MappingProxyType
from typing import Mapping, NamedTuple


class Layer(NamedTuple):
    """One stable content layer."""

    id: int
    slug: str
    name: str


LAYERS: tuple[Layer, ...] = (
    Layer(1, "foundation", "感知与硬件"),
    Layer(2, "connectivity", "无线接入"),
    Layer(3, "network", "网络协议"),
    Layer(4, "computing", "计算平台"),
    Layer(5, "intelligence", "边缘智能"),
    Layer(6, "security", "安全与隐私"),
    Layer(7, "applications", "综合应用"),
    Layer(8, "frontier", "前沿方向"),
)

LAYER_BY_ID: Mapping[int, Layer] = MappingProxyType({layer.id: layer for layer in LAYERS})
LAYER_BY_SLUG: Mapping[str, Layer] = MappingProxyType({layer.slug: layer for layer in LAYERS})
LAYER_BY_NAME: Mapping[str, Layer] = MappingProxyType({layer.name: layer for layer in LAYERS})
LAYER_ID_BY_SLUG: Mapping[str, int] = MappingProxyType(
    {layer.slug: layer.id for layer in LAYERS}
)


def layer_by_id(value: int) -> Layer:
    try:
        return LAYER_BY_ID[value]
    except KeyError:
        raise ValueError(f"unknown layer id: {value}") from None


def layer_by_slug(value: str) -> Layer:
    try:
        return LAYER_BY_SLUG[value]
    except KeyError:
        raise ValueError(f"unknown layer slug: {value}") from None


def layer_by_name(value: str) -> Layer:
    try:
        return LAYER_BY_NAME[value]
    except KeyError:
        raise ValueError(f"unknown layer name: {value}") from None
