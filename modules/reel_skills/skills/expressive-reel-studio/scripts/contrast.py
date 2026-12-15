#!/usr/bin/env python3
"""sRGB colour-pair contrast check. Not a complete video accessibility audit."""
from __future__ import annotations
import argparse
import json
import re

def luminance(hex_color: str) -> float:
    if not isinstance(hex_color, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', hex_color):
        raise ValueError('Use an exact six-digit sRGB hex colour, e.g. #202329.')
    rgb = [int(hex_color[i:i+2],16)/255 for i in (1,3,5)]
    linear = [c/12.92 if c <= 0.04045 else ((c+.055)/1.055)**2.4 for c in rgb]
    return sum(c*w for c,w in zip(linear,(.2126,.7152,.0722)))

def contrast(foreground: str, background: str) -> float:
    a,b = sorted([luminance(foreground),luminance(background)], reverse=True)
    return (a+.05)/(b+.05)

def main() -> int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('foreground'); p.add_argument('background')
    a=p.parse_args()
    try:
        ratio=contrast(a.foreground,a.background)
    except ValueError as exc:
        p.error(str(exc))
    print(json.dumps({'contrast_ratio':round(ratio,3),'passes_4_5_house_floor':ratio>=4.5,
                      'scope':'solid sRGB colour pair only; inspect actual rendered backgrounds'}))
    return 0 if ratio>=4.5 else 1
if __name__=='__main__': raise SystemExit(main())
