#!/usr/bin/env python3
"""Inspect local Full HD reel metadata and optionally decode; never certify creative quality."""
from __future__ import annotations
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import shutil
import subprocess
from typing import Any

def rate(value: Any) -> float:
    try: return float(Fraction(str(value)))
    except (ValueError,ZeroDivisionError): return 0.0

def evaluate_probe(data: dict[str, Any], width: int=1080, height: int=1920,
                   fps: float=30.0, require_audio: bool=True) -> dict[str, Any]:
    errors,warnings=[],[]
    streams=data.get('streams',[])
    videos=[s for s in streams if s.get('codec_type')=='video' and not s.get('disposition',{}).get('attached_pic')]
    audios=[s for s in streams if s.get('codec_type')=='audio']
    actual={}
    if not videos: errors.append('No video stream.')
    else:
        v=videos[0]
        actual={k:v.get(k) for k in ('codec_name','width','height','pix_fmt','avg_frame_rate','r_frame_rate','sample_aspect_ratio')}
        if (v.get('width'),v.get('height'))!=(width,height): errors.append('Export dimensions do not meet the requested Full HD contract.')
        if v.get('codec_name')!='h264': errors.append('Expected H.264 video.')
        if v.get('pix_fmt')!='yuv420p': errors.append('Expected yuv420p pixel format.')
        if abs(rate(v.get('avg_frame_rate'))-fps)>.05: errors.append('Average fps differs from selected output rate.')
        if abs(rate(v.get('r_frame_rate'))-fps)>.05: warnings.append('Nominal fps differs; inspect timestamp cadence.')
        sar=v.get('sample_aspect_ratio')
        if sar not in (None,'N/A','1:1'): errors.append('Non-square sample aspect ratio.')
        rotations=[v.get('tags',{}).get('rotate',0)]+[side.get('rotation',0) for side in v.get('side_data_list',[])]
        for rotation in rotations:
            try:
                if float(rotation)%360 != 0: errors.append('Rotation metadata present; verify physical export orientation.')
            except (ValueError,TypeError): warnings.append('Could not parse rotation metadata.')
    try: duration=float(data.get('format',{}).get('duration',0))
    except (ValueError,TypeError): duration=0
    if not math.isfinite(duration) or duration<=0: errors.append('Missing or invalid positive duration.')
    actual['duration_seconds']=duration
    format_name=data.get('format',{}).get('format_name','')
    if 'mp4' not in format_name.split(','): errors.append('Expected MP4-compatible container.')
    if require_audio and not audios: errors.append('Required audio stream is absent.')
    actual['audio_stream_count']=len(audios)
    if audios:
        a=audios[0]
        actual['audio_codec']=a.get('codec_name'); actual['audio_sample_rate']=a.get('sample_rate')
        if a.get('codec_name')!='aac': errors.append('Expected AAC audio.')
        if str(a.get('sample_rate'))!='48000': errors.append('Expected 48 kHz audio.')
        if a.get('channels') not in (1,2): warnings.append('Verify multichannel audio downmix for phone playback.')
    warnings.append('Metadata does not prove native source detail, audible speech, constant frame cadence, lip sync or visual quality.')
    return {'passed':not errors,'scope':'technical metadata only','actual':actual,'errors':errors,'warnings':warnings}

def main() -> int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path); p.add_argument('--landscape',action='store_true')
    p.add_argument('--silent',action='store_true',help='Only for an intentionally silent brief, not missing narration.')
    p.add_argument('--decode',action='store_true'); p.add_argument('--timeout',type=int,default=120)
    a=p.parse_args()
    try:
        if a.timeout<1: raise ValueError('timeout must be positive.')
        path=a.video.expanduser().resolve()
        if not path.is_file(): raise ValueError('Input must be an existing local media file.')
        ffprobe=shutil.which('ffprobe')
        if not ffprobe: raise ValueError('ffprobe is not installed.')
        result=subprocess.run([ffprobe,'-v','error','-show_streams','-show_format','-of','json',str(path)],
                              capture_output=True,text=True,timeout=a.timeout,check=False)
        if result.returncode: raise ValueError(f'ffprobe failed: {result.stderr.strip()}')
        w,h=(1920,1080) if a.landscape else (1080,1920)
        report=evaluate_probe(json.loads(result.stdout),w,h,require_audio=not a.silent)
        if a.decode:
            ffmpeg=shutil.which('ffmpeg')
            if not ffmpeg: raise ValueError('ffmpeg is required for --decode.')
            decode=subprocess.run([ffmpeg,'-nostdin','-v','error','-xerror','-i',str(path),'-map','0:v:0',
                                   '-map','0:a?','-f','null','-'],capture_output=True,text=True,
                                  timeout=a.timeout,check=False)
            report['decode_passed']=decode.returncode==0 and not decode.stderr.strip()
            if not report['decode_passed']:
                report['errors'].append('Decode check failed: '+decode.stderr.strip()[:1000])
                report['passed']=False
        print(json.dumps(report,ensure_ascii=False,indent=2))
        return 0 if report['passed'] else 1
    except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
        print(json.dumps({'passed':False,'errors':[str(exc)]},ensure_ascii=False,indent=2))
        return 2
if __name__=='__main__': raise SystemExit(main())
