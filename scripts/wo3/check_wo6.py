#!/usr/bin/env python3
"""Deterministic WO-0006 regression checks against a separately served baseline build."""
import argparse
import base64
from contextlib import contextmanager
import io
import json
from pathlib import Path
from statistics import median
import shutil

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[2] / 'docs/wo-0006-evidence'
FLAGS = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']
CAPTURE = """({time, strength, state, fixed}) => {
  const p = __pkpilot, s = p.scene, saved = s.layers;
  p.captureReset(); p.holdEye(state); p.set({breath:strength, hair:strength});
  if (fixed) s.layers = saved.filter(l => ['background','foreground'].includes(l.def.name));
  try { p.setTime(time); return s.canvas.toDataURL(); } finally { s.layers = saved; }
}"""


@contextmanager
def fixtures():
    dist = OUT.parents[1] / 'dist'
    replica = dist / '__wo6-fixture'
    data = json.loads((dist / 'parts/manifest.json').read_text())
    created = []
    try:
        replica.mkdir()
        created.append(replica)
        for directory in ('parts','master'):
            shutil.copytree(dist/directory,replica/directory)
        edits = {
            'edited': {**data,'rig':{**data['rig'],'breath':{**data['rig']['breath'],'headLift':12}}},
            'bad-schema': {**data,'schemaVersion':999},
            'bad-rect': {**data,'layers':[dict(data['layers'][0],rect=[0,0,0,4]),*data['layers'][1:]]},
            'missing': {**data,'reference':'master/missing.png'},
            'bad-dimensions': {**data,'layers':[dict(data['layers'][0],rect=[0,0,1,1]),*data['layers'][1:]]},
        }
        for name, manifest in edits.items():
            root = dist/f'__wo6-{name}'
            root.mkdir()
            created.append(root)
            (root/'parts').mkdir()
            (root/'parts/manifest.json').write_text(json.dumps(manifest))
            (root/'master').symlink_to('../__wo6-fixture/master',target_is_directory=True)
            for item in (replica/'parts').iterdir():
                if item.name != 'manifest.json':
                    (root/'parts'/item.name).symlink_to('../../__wo6-fixture/parts/'+item.name,
                                                        target_is_directory=item.is_dir())
        yield
    finally:
        for root in reversed(created):
            shutil.rmtree(root)


def open_page(browser, url, mobile=False, ready=True):
    page = browser.new_page(viewport={'width':390,'height':844} if mobile else {'width':1440,'height':900},
                            device_scale_factor=2 if mobile else 1, is_mobile=mobile, has_touch=mobile)
    page.goto(url)
    if ready:
        page.wait_for_function('window.__pkpilot?.ready', timeout=10000)
    return page


def frame(page, time, strength, state='open', fixed=False):
    data = page.evaluate(CAPTURE, dict(time=time, strength=strength, state=state, fixed=fixed))
    return np.array(Image.open(io.BytesIO(base64.b64decode(data.split(',')[1]))).convert('RGBA'))


def differences(a, b):
    return int(np.any(a != b, axis=2).sum())


def visual(browser, base, new):
    results = []
    evidence = []
    cases = [(t,s,e) for t in (0,1.15,3.45) for s in (.5,1) for e in ('open','half','closed')]
    for mobile in (False, True):
        for mode in ('','?expressive=1','?gesture=1'):
            before = open_page(browser,base+mode,mobile)
            after = open_page(browser,new+mode,mobile)
            selected = cases if not mode else [(t,.5,e) for t in (0,3.5,4.35,4.7,5.7,7.2) for e in ('open','half','closed')]
            for t,s,e in selected:
                left,right = frame(before,t,s,e), frame(after,t,s,e)
                count = differences(left,right)
                results.append(dict(mobile=mobile,mode=mode,time=t,strength=s,state=e,changed=count))
                if not mobile and ((mode == '' and t == 1.15 and s == 1 and e == 'half')
                                   or (mode == '?expressive=1' and t == 4.7 and e == 'open')):
                    delta = np.max(np.abs(left.astype(np.int16)-right),axis=2).astype(np.uint8)
                    evidence.append((left,right,Image.fromarray(delta).convert('RGBA')))
            before.close()
            after.close()
    sheet=Image.new('RGB',(3*410,len(evidence)*392),'#201c26')
    from PIL import ImageDraw
    draw=ImageDraw.Draw(sheet)
    for row, group in enumerate(evidence):
        for col, (array,label) in enumerate(zip(group,('Baseline','WO-0006','Absolute pixel delta'))):
            img=array if isinstance(array,Image.Image) else Image.fromarray(array)
            img=img.resize((410,372),Image.Resampling.LANCZOS)
            sheet.paste(img,(col*410,row*392),img)
            draw.text((col*410+8,row*392+374),label,fill='white')
    sheet.save(OUT/'pixel-comparison.png')
    return results


def integrations(browser, url):
    primary = open_page(browser,url+'?expressive=1')
    replica = open_page(browser,url+'?expressive=1&package=__wo6-fixture')
    changed = open_page(browser,url+'?package=__wo6-edited')
    default = open_page(browser,url)
    replica_delta = [differences(frame(primary,t,.5),frame(replica,t,.5)) for t in (0,3.5,4.6,7.2)]
    edit_delta = differences(frame(changed,1.15,1),frame(default,1.15,1))
    fixed = [differences(frame(primary,t,0,fixed=True),frame(primary,t,1,fixed=True)) for t in (0,1.15,4.7,7.2)]
    for page in (primary,replica,changed):
        page.close()
    errors={}
    for fixture in ('bad-schema','bad-rect','missing','bad-dimensions'):
        page=open_page(browser,url+'?package=__wo6-'+fixture,ready=False)
        page.locator('#fallback').wait_for(state='visible')
        errors[fixture]=page.locator('#fallback').inner_text()
        assert errors[fixture].startswith('Artwork package:') and not page.evaluate('!!window.__pkpilot?.ready')
        page.close()

    default.evaluate("""() => {
      const p=__pkpilot,s=p.scene;
      p.captureReset();
      const draw=s.draw.bind(s);
      window.states=[];
      s.draw=()=>{ draw(); if (!s.paused && states.at(-1)!==s.eyeState) states.push(s.eyeState); };
      p.play();
    }""")
    default.wait_for_function('states.length >= 5',timeout=10000)
    blink=default.evaluate('states.slice(0,5)')
    default.close()
    inspector=open_page(browser,url+'inspector.html?package=__wo6-fixture',ready=False)
    inspector.locator('#facts dt').first.wait_for()
    inspector.locator('[data-eyes=closed]').click()
    assert inspector.locator('[data-eyes=closed]').get_attribute('aria-pressed')=='true'
    for mode in ('exploded','parts','reference','composite'):
        inspector.locator(f'[data-mode={mode}]').click()
        assert inspector.locator('#status').inner_text().startswith(mode)
    inspector.close()
    assert not any(replica_delta+fixed) and edit_delta>0
    assert blink == ['open','half','closed','half','open']
    return dict(replica_changed=replica_delta,metadata_changed=edit_delta,static_changes=fixed,
                invalid=errors,blink=blink,inspector='PASS')


def perf_round(browser,url,mobile,seconds):
    page=open_page(browser,url,mobile)
    page.wait_for_function('window.__pkpilot.scene.frames.length > 20')
    gpu=page.evaluate("""() => {
        const s=__pkpilot.scene, g=s.gl, glInfo=g.getExtension('WEBGL_debug_renderer_info');
        let count=0, bytes=0;
        for (const l of s.layers) {
          const copies=l.texes ? Object.keys(l.texes).length : 1;
          count+=copies;
          let [, , w, h]=l.def.rect;
          for (;;) {
            bytes+=w*h*4*copies;
            if(w===1 && h===1) break;
            w=Math.max(1,Math.floor(w/2)); h=Math.max(1,Math.floor(h/2));
          }
        }
        return { count, bytes, renderer:g.getParameter(glInfo.UNMASKED_RENDERER_WEBGL),
                 loading:s.bootAt+s.firstFrameMs };
    }""")
    page.evaluate('__pkpilot.reset()')
    page.wait_for_timeout(seconds*1000)
    intervals=page.evaluate('__pkpilot.scene.frames')
    assert len(intervals)>20
    page.close()
    return dict(gpu,fps=float(1000/np.mean(intervals)),p95=float(np.percentile(intervals,95)),samples=len(intervals))


def performance(browser,base,new,seconds,rounds):
    output={}
    for mobile in (False,True):
        samples={'baseline':[],'current':[]}
        for n in range(rounds):
            pair=[('baseline',base),('current',new)]
            if n%2: pair.reverse()
            for label,url in pair:
                values=perf_round(browser,url,mobile,seconds)
                samples[label].append(values)
                print(mobile,n,label,values,flush=True)
        summary={label:{f:median([item[f] for item in rows]) for f in ('fps','p95','count','bytes','loading')}
                 for label,rows in samples.items()}
        changes={f:100*(summary['current'][f]/summary['baseline'][f]-1) for f in ('fps','p95')}
        passed=(summary['baseline']['count']==summary['current']['count']
                and summary['baseline']['bytes']==summary['current']['bytes']
                and all(abs(v)<=5 for v in changes.values()))
        output['mobile_emulation' if mobile else 'desktop']=dict(samples=samples,summary=summary,delta_percent=changes,passed=passed)
    return output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline')
    parser.add_argument('current')
    parser.add_argument('--performance',action='store_true')
    parser.add_argument('--seconds',type=int,default=8)
    parser.add_argument('--rounds',type=int,default=3)
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=FLAGS)
        if args.performance:
            result=performance(browser,args.baseline,args.current,args.seconds,args.rounds)
            (OUT/'performance.json').write_text(json.dumps(result,indent=2)+'\n')
        else:
            with fixtures():
                result=dict(frames=visual(browser,args.baseline,args.current),integration=integrations(browser,args.current))
            (OUT/'qa.json').write_text(json.dumps(result,indent=2)+'\n')
            assert not any(row['changed'] for row in result['frames'])
        browser.close()


if __name__=='__main__':
    main()
