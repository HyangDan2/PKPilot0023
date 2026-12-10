#!/usr/bin/env python3
"""Production WebGL2 evidence for B0.2 Gate 1 (head, forearm and wrist)."""
import argparse
import base64
import io
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

from check_gate_c import SOFTWARE, START, visit
from check_wo6 import perf_round

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/b02/evidence'
WORK = ROOT / 'work/b02'
CAPTURE = """({time,strength,state,only}) => {
  const p = __pkpilot, s = p.scene, all = s.layers;
  p.captureReset(); p.holdEye(state); p.set({breath:strength,hair:strength});
  if(only.length) s.layers = all.filter(l=>only.includes(l.def.name));
  try {p.setTime(time); return [s.canvas.toDataURL(),s.originX,s.originY,s.scale];}
  finally {s.layers=all;}
}"""


def page_for(browser, url, suffix='', mobile=False):
    page, errors = visit(browser, url, mobile=mobile, suffix=suffix)
    page.wait_for_function('window.__pkpilot?.ready')
    return page, errors


def capture(page, time, strength=.74, state='open', only=()):
    data,x,y,k = page.evaluate(CAPTURE,dict(time=time,strength=strength,state=state,only=list(only)))
    return Image.open(io.BytesIO(base64.b64decode(data.split(',')[1]))).convert('RGBA'),(x,y,k)


def crop(image, geo, rect):
    x,y,k = geo
    a,b,c,d = rect
    return image.crop(tuple(round(v) for v in (x+k*a,y+k*b,x+k*c,y+k*d)))


def changed(a,b):
    return int(np.count_nonzero(np.any(np.asarray(a)!=np.asarray(b),axis=2)))


def sheet(rows, filename, size):
    w,h=size
    output=Image.new('RGB',(max(map(len,rows))*w,len(rows)*(h+20)),'#201d27')
    labels=ImageDraw.Draw(output)
    for j,row in enumerate(rows):
        for i,(label,im) in enumerate(row):
            x,y=i*w,j*(h+20)
            im.thumbnail((w,h),Image.Resampling.LANCZOS)
            output.paste(im,(x+(w-im.width)//2,y),im)
            labels.text((x+4,y+h+3),label,fill='white')
    output.save(OUT/filename)


def track(rest, posed, geo, rect):
    a,b=(cv2.cvtColor(np.asarray(crop(im,geo,rect)),cv2.COLOR_RGBA2GRAY) for im in (rest,posed))
    sources=cv2.goodFeaturesToTrack(a,maxCorners=50,qualityLevel=.025,minDistance=3)
    expect,status,_=cv2.calcOpticalFlowPyrLK(a,b,sources,None,winSize=(23,23),maxLevel=3)
    reverse,back,_=cv2.calcOpticalFlowPyrLK(b,a,expect,None,winSize=(23,23),maxLevel=3)
    flags=status.ravel().astype(bool)&back.ravel().astype(bool)
    flags&=np.linalg.norm((reverse-sources).reshape(-1,2),axis=1)<1.5
    shift=(expect-sources).reshape(-1,2)[flags]
    assert len(shift)>4
    distances=np.linalg.norm(shift,axis=1)
    return {'features':len(shift),'median_screen_px':round(float(np.median(distances)),2),
            'median_stage_px':round(float(np.median(distances)/geo[2]),2)}


def qa(browser, baseline, url):
    results={'baseline':{},'ranges':{},'mobile':{}}
    idle,idle_errors=page_for(browser,url)
    assert idle.locator('#breath').input_value()=='74' and idle.locator('#hair').input_value()=='74'
    for mode in ('','gesture','expressive'):
        before,err_b=page_for(browser,baseline,f'?{mode}=1' if mode else '')
        after,err_a=page_for(browser,url,f'?{mode}=1' if mode else '?idle=b01')
        assert after.locator('#breath').input_value()=='50'
        checks=[changed(capture(before,t,s,state)[0],capture(after,t,s,state)[0])
                for t in (0,1.15,4.7) for s in (.5,1) for state in ('open','half','closed')]
        assert not any(checks) and not (err_a+err_b)
        results['baseline'][mode or 'idle']=checks
        before.close()
        after.close()

    for joint, options, times, rect, roi in (
        ('head',(4,8,12),(3.75,5.95,7.9),(320,115,865,780),(440,338,747,545)),
        ('arm',(1,2,3),(4.5,5.08,7.08),(660,750,1068,1240),(855,768,1055,910)),
    ):
        rows=[]
        for value in options:
            page,errors=page_for(browser,url,f'?articulation={joint}&range={value}')
            row=[]
            motion=[]
            for i,time in enumerate(times):
                target,geo=capture(page,time,1)
                source,_=capture(idle,time,1)
                row.append((f'{joint} {value} / {time:g}s',crop(target,geo,rect)))
                motion.append(track(source,target,geo,roi))
            fixed=('background','foreground')
            static=[changed(capture(page,t,s,only=fixed)[0],capture(idle,t,s,only=fixed)[0])
                    for t in times for s in (.74,1)]
            contact=[changed(crop(*capture(page,t,s), (15,1320,248,1444)),
                             crop(*capture(idle,t,s), (15,1320,248,1444))) for t in times for s in (.74,1)]
            neutral=[changed(capture(page,t,s)[0],capture(idle,t,s)[0])
                     for t in (0,10) for s in (.74,1)]
            assert not any(static+contact+neutral) and not errors
            results['ranges'][f'{joint}-{value}']=dict(features=motion,static=static,contact=contact,neutral=neutral)
            # Compare the patched strand at representative head poses and all eye states.
            if joint=='head' and value==4:
                blink_rows=[]
                for t in (3.75,5.95,7.9):
                    blink_rows.append([(f'{t:g}s {state}',crop(*capture(page,t,1,state),rect))
                                       for state in ('open','half','closed')])
                sheet(blink_rows,'head-blink-states.png',(260,290))
            rows.append(row)
            page.close()
        sheet(rows,f'{joint}-range.png',(270,292))
    assert not idle_errors
    idle.close()
    for joint,time in (('head',3.75),('arm',4.5)):
        page,errors=page_for(browser,url,f'?articulation={joint}',mobile=True)
        normal,normal_err=page_for(browser,url,mobile=True)
        count=changed(capture(page,time)[0],capture(normal,time)[0])
        overflow=page.evaluate('document.documentElement.scrollWidth-innerWidth')
        assert count and not overflow and not (errors+normal_err)
        results['mobile'][joint]={'changed':count,'overflow':overflow}
        page.close()
        normal.close()
    return results


def wrist_isolation(browser, url):
    arm, errors = page_for(browser, url, '?articulation=arm')
    no_wrist = browser.new_page(viewport={'width':1440,'height':900})
    manifest = json.loads((ROOT/'public/parts/manifest.json').read_text())
    manifest['rig']['articulation']['arm']['wristCue'][0] = 0
    no_wrist.route('**/parts/manifest.json', lambda route: route.fulfill(json=manifest))
    no_wrist.goto(url+'?articulation=arm')
    no_wrist.wait_for_function('window.__pkpilot?.ready')
    palm = (850,772,1055,924)
    lifted, geo = capture(arm,4.5,0)
    lowered, _ = capture(arm,7.08,0)
    elbow_only, _ = capture(no_wrist,4.5,0)
    result = {'wristOnly':track(elbow_only,lifted,geo,palm),
              'armBetweenPoses':track(lifted,lowered,geo,palm)}
    assert not errors and result['armBetweenPoses']['median_screen_px'] > 5.77
    arm.close()
    no_wrist.close()
    return result


def record(browser,url,suffix,name,seconds):
    page,errors=page_for(browser,url,suffix)
    page.evaluate(START,{'strength':.74,'record':True})
    page.wait_for_function('ms=>performance.now()-gateC.started>=ms',arg=seconds*1000,timeout=(seconds+20)*1000)
    stats=page.evaluate("""() => ({eyes:gateC.eyes,draws:gateC.frames.length,
       sceneSeconds:__pkpilot.scene.time, contextLoss:losses})""")
    data=page.evaluate('gateC.finish()')
    page.close()
    sequence=['open','half','closed','half','open']
    states=[value[0] for value in stats['eyes']]
    full=(len(states)-1)//4
    assert full>=2 and not errors and not stats['contextLoss']
    for i in range(full):
        assert states[i*4:i*4+5]==sequence
    stats['completeBlinks']=full
    raw=WORK/f'{name}.webm'
    raw.write_bytes(base64.b64decode(data.split(',')[1]))
    return stats


def encode(records):
    for name, stats in records.items():
        video=OUT/f'{name}.mp4'
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(WORK/f'{name}.webm'),'-an','-c:v','libx264',
                        '-threads','3','-pix_fmt','yuv420p','-crf','20','-fps_mode','vfr',
                        '-movflags','+faststart',str(video)],check=True)
        stats['seconds']=float(subprocess.check_output(['ffprobe','-v','error','-show_entries',
                                  'format=duration','-of','csv=p=0',str(video)]))
        assert stats['seconds']>=30


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline')
    parser.add_argument('candidate')
    parser.add_argument('--record',action='store_true')
    parser.add_argument('--performance',action='store_true')
    parser.add_argument('--wrist',action='store_true')
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    WORK.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=SOFTWARE)
        if args.wrist:
            wrist = wrist_isolation(browser,args.candidate)
        elif args.performance:
            samples = {}
            for n in range(2):
                profiles = [
                    ('baseline', args.baseline), ('rollback', args.candidate+'?idle=b01'),
                    ('idle-C', args.candidate), ('head', args.candidate+'?articulation=head'),
                    ('arm', args.candidate+'?articulation=arm'),
                ]
                for key, url in (reversed(profiles) if n else profiles):
                    data = perf_round(browser,url,False,6)
                    samples.setdefault(key, []).append(data)
                    print(key, data, flush=True)
        elif args.record:
            records={name:record(browser,args.candidate,f'?articulation={name}',name,33)
                     for name in ('head','arm')}
        else:
            result=qa(browser,args.baseline,args.candidate)
        browser.close()
    if args.wrist:
        (OUT/'wrist-isolation.json').write_text(json.dumps(wrist,indent=2)+'\n')
    elif args.performance:
        (OUT/'performance.json').write_text(json.dumps(samples,indent=2)+'\n')
    elif args.record:
        encode(records)
        (OUT/'recordings.json').write_text(json.dumps(records,indent=2)+'\n')
    else:
        (OUT/'qa.json').write_text(json.dumps(result,indent=2)+'\n')
