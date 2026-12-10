#!/usr/bin/env python3
"""Render HF01 review profiles without changing the production package selection."""
import argparse
import base64
import io
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from check_gate_c import START, SOFTWARE, visit

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/wo-0006-hf01-evidence'
REGION = (609, 460, 747, 546)
STATES = ('open', 'half', 'closed')
CAPTURE = """({state,strength,t,layers}) => {
  const p=__pkpilot,s=p.scene,saved=s.layers;
  p.captureReset(); p.holdEye(state); p.set({breath:strength,hair:strength});
  if (layers.length) s.layers=saved.filter(l=>layers.includes(l.def.name));
  try {
    p.setTime(t);
    return {png:s.canvas.toDataURL(),x:s.originX,y:s.originY,scale:s.scale};
  } finally {s.layers=saved;}
}"""


def capture(page, state='open', strength=0, t=0, layers=()):
    data=page.evaluate(CAPTURE,dict(state=state,strength=strength,t=t,layers=list(layers)))
    image=Image.open(io.BytesIO(base64.b64decode(data['png'].split(',')[1]))).convert('RGBA')
    return image,(data['x'],data['y'],data['scale'])


def crop(image, geo, rect=REGION):
    x,y,k=geo
    a,b,c,d=rect
    return image.crop(tuple(round(v) for v in (x+a*k,y+b*k,x+c*k,y+d*k)))


def delta(a,b):
    return int(np.count_nonzero(np.any(np.asarray(a)!=np.asarray(b),axis=2)))


def contact(rows, path, cell=(260,170)):
    w,h=cell
    out=Image.new('RGB',(len(rows[0])*w,len(rows)*(h+24)),'#201d28')
    labels=ImageDraw.Draw(out)
    for j,row in enumerate(rows):
        for i,(label,img) in enumerate(row):
            x,y=i*w,j*(h+24)
            img=img.copy()
            img.thumbnail((w,h),Image.Resampling.LANCZOS)
            out.paste(img,(x+(w-img.width)//2,y),img)
            labels.text((x+6,y+h+5),label,fill='white')
    out.save(path)


def review_page(browser, url, profile=None):
    if profile is None:
        page, errors = visit(browser, url)
    else:
        manifest = json.loads((ROOT/'public/parts/manifest.json').read_text())
        rig=manifest['rig']
        rig['breath'].update(profile['breath'])
        rig['hair']['span']=profile['hairSpan']
        weights={'hair_front':profile['frontWeight'],'hair_side':profile['sideWeight']}
        for layer in manifest['layers']:
            if layer['name'] in weights:
                layer['motion']['hair']=weights[layer['name']]
        page=browser.new_page(viewport={'width':1440,'height':900})
        errors=[]
        page.on('pageerror',lambda error: errors.append(str(error)))
        page.on('console',lambda msg: errors.append(msg.text) if msg.type=='error' else None)
        page.route('**/parts/manifest.json',lambda route:route.fulfill(json=manifest))
        page.goto(url)
    page.wait_for_function('window.__pkpilot?.ready')
    return page, errors


def record(page, name, seconds, strength):
    page.evaluate(START,dict(strength=strength,record=True))
    page.wait_for_function('ms=>performance.now()-gateC.started>=ms',arg=seconds*1000,timeout=(seconds+20)*1000)
    result=page.evaluate("""() => ({eyes:gateC.eyes, draws:gateC.frames.length,
      sceneSeconds:__pkpilot.scene.time, geometry:[__pkpilot.scene.originX,__pkpilot.scene.originY,
      __pkpilot.scene.scale], sliders:['breath','hair'].map(id=>document.getElementById(id).value)})""")
    data=page.evaluate('gateC.finish()')
    raw=ROOT/'work/hf01'/f'{name}.webm'
    raw.write_bytes(base64.b64decode(data.split(',')[1]))
    sequence=['open','half','closed','half','open']
    states=[item[0] for item in result['eyes']]
    complete=(len(states)-1)//4
    for index in range(complete):
        assert states[index*4:index*4+5]==sequence,states
    assert complete >= (3 if seconds>30 else 1)
    result.update(completedBlinks=complete)
    return result


def analyze(browser,old_url,new_url,profiles):
    old, old_errors=review_page(browser,old_url)
    new, new_errors=review_page(browser,new_url)
    rows=[]
    changes={}
    for label,layers in [('Composite',()),('Eyes',('eyes',)),('Hair',('hair_front','hair_side'))]:
        row=[]
        for state in STATES:
            a,geo=capture(old,state,layers=layers)
            b,_=capture(new,state,layers=layers)
            for prefix,pic in (('Before',a),('After',b)):
                panel=crop(pic,geo).resize((276,172),Image.Resampling.NEAREST)
                row.append((f'{label} {state} {prefix}',panel))
            if not layers:
                diff=np.any(np.asarray(a)!=np.asarray(b),axis=2)
                x,y,k=geo
                allowed=np.zeros_like(diff)
                allowed[round(y+490*k):round(y+551*k),round(x+687*k):round(x+725*k)]=True
                changes[state]={'changed':int(diff.sum()),'outside':int((diff & ~allowed).sum())}
        rows.append(row)
    assert changes['open']['changed']==0 and all(not v['outside'] for v in changes.values())
    assert changes['half']['changed']>0 and changes['closed']['changed']>0
    contact(rows,OUT/'blink-layers.png',(276,172))
    # Confirm Open also regresses exactly while the original motion runs at its two strengths.
    open_motion=[delta(capture(old,strength=s,t=t)[0],capture(new,strength=s,t=t)[0])
                 for s in (.5,1) for t in (1.15,3.45)]
    assert not any(open_motion)
    recordings={'before':record(old,'before',12,.5)}
    old.close()
    new.close()

    motion={}
    motion_panels=[]
    for name,profile in profiles.items():
        page,errors=review_page(browser,new_url,profile)
        profile_rows=[]
        static=[]
        for strength in (profile['strength'],1):
            before,geo=capture(page,strength=strength,t=1.15)
            after,_=capture(page,strength=strength,t=3.45)
            fixed=('background','foreground')
            static.append(delta(capture(page,strength=strength,t=1.15,layers=fixed)[0],
                                capture(page,strength=strength,t=3.45,layers=fixed)[0]))
            for label,rect in [('neck & hair',(350,145,780,680)),('hands & bar',(0,780,1086,1448))]:
                for k,im in enumerate((before,after)):
                    profile_rows.append((f'{name} {strength:.0%} {label} {k+1}',crop(im,geo,rect)))
        motion_panels.extend([profile_rows[:4],profile_rows[4:]])
        assert not any(static)
        motion[name]={'staticChangesAtDefaultAndMax':static}
        recordings[name]=record(page,name,33,profile['strength'])
        assert not errors,errors
        page.close()
    assert not (old_errors+new_errors),old_errors+new_errors
    contact(motion_panels,OUT/'motion-boundaries.png',(290,180))
    return {'blinkRegression':changes,'openMotionChangedPixels':open_motion,
            'motion':motion,'recordings':recordings}


def contact_qa(browser, url, profiles):
    results = {}
    for name, profile in profiles.items():
        page, errors = review_page(browser, url, profile)
        results[name] = []
        for strength in (profile['strength'], 1):
            contact_frames, strand_changes = [], []
            for time in (1.15, 3.45):
                opened, geo = capture(page, 'open', strength, time)
                closed, _ = capture(page, 'closed', strength, time)
                box = (702, 515, 705, 524)
                strand_changes.append(delta(crop(opened, geo, box), crop(closed, geo, box)))
                contact_frames.append(crop(opened, geo, (15, 1320, 248, 1444)))
            contact_changes = delta(*contact_frames)
            assert not contact_changes and not any(strand_changes)
            results[name].append({
                'strength': strength, 'barHandAcrossPhasesChangedPixels': contact_changes,
                'strandCoreOpenVsClosedChangedPixels': strand_changes,
            })
        assert not errors
        page.close()
    return results


def encode(result):
    for name in ('A','B','C'):
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(ROOT/f'work/hf01/{name}.webm'),
                        '-c:v','libx264','-threads','3','-crf','20','-pix_fmt','yuv420p','-fps_mode','vfr',
                        '-movflags','+faststart',str(OUT/f'motion-{name}.mp4')],check=True)
        duration=subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration',
                                          '-of','csv=p=0',str(OUT/f'motion-{name}.mp4')])
        result['recordings'][name]['videoSeconds']=float(duration)
        assert float(duration)>=30
    x,y,k=result['recordings']['A']['geometry']
    left,top,right,bottom=REGION
    w=int((right-left)*k)//2*2
    h=int((bottom-top)*k)//2*2
    shape=f'{w}:{h}:{int(x+left*k)}:{int(y+top*k)}'
    labels=('Before','HF01')
    crop_filters=[]
    for i,label in enumerate(labels):
        crop_filters.append(f"[{i}:v]crop={shape},scale=420:262,setsar=1,drawtext=text='{label}':"
                            f'x=10:y=10:fontcolor=white:fontsize=20:box=1:boxcolor=black@0.6[v{i}]')
    filters=';'.join(crop_filters)+';[v0][v1]hstack=shortest=1'
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(ROOT/'work/hf01/before.webm'),'-i',
                    str(ROOT/'work/hf01/A.webm'),'-filter_complex_threads','2','-filter_complex',filters,
                    '-c:v','libx264','-threads','3','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',
                    str(OUT/'blink-before-after.mp4')],check=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline')
    parser.add_argument('current')
    parser.add_argument('--contact-only', action='store_true')
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    (ROOT/'work/hf01').mkdir(parents=True,exist_ok=True)
    profiles=json.loads((ROOT/'docs/wo-0006-hf01-profiles.json').read_text())
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=SOFTWARE)
        if not args.contact_only:
            result=analyze(browser,args.baseline,args.current,profiles)
        contacts=contact_qa(browser,args.current,profiles)
        browser.close()
    (OUT/'contact-qa.json').write_text(json.dumps(contacts,indent=2)+'\n')
    if not args.contact_only:
        encode(result)
        (OUT/'runtime-qa.json').write_text(json.dumps(result,indent=2)+'\n')
