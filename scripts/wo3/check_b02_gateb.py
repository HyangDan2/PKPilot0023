#!/usr/bin/env python3
"""Gate B regression, fixed-step motion evidence, capture, and performance."""
import argparse
import json
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

import check_b02_gate1 as gate
from check_b02_gate1 import capture, changed, crop, page_for, SOFTWARE
from check_b02_rev01 import compare_video
from check_wo6 import perf_round

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/b02/gate-b-evidence'
WORK=ROOT/'work/gate-b'
FIXED=('background','foreground')


def trace_springs(browser, current):
    traces={}
    for preset in ('damped','quick'):
        page,errors=page_for(browser,current,'?gateb=head-hair&spring='+preset)
        traces[preset]=page.evaluate("""() => {
          const s=__pkpilot.scene;
          return Array.from({length:1001},(_,i)=>[i/100,s.spring(i/100)]);
        }""")
        assert not errors
        page.close()
    chart=Image.new('RGB',(900,340),'#18202a')
    d=ImageDraw.Draw(chart)
    d.text((52,12),'Hair tip residual • stage px before layer weights',fill='white')
    for v in range(-6,7,2):
        y=154-v*16
        d.line((50,y,868,y),fill='#425160')
        d.text((14,y-5),str(v),fill='#dce7ed')
    for n in range(11):
        x=50+81.8*n
        d.line((x,55,x,255),fill='#313c46')
        d.text((x,268),f'{n}s',fill='#dce7ed')
    summary={}
    for (preset,samples),color in zip(traces.items(),('#66e3cb','#ffa36d')):
        d.line([(50+81.8*t,154-16*p) for t,p in samples],fill=color,width=2)
        d.text((52 if preset=='damped' else 190,295),preset,fill=color)
        # Final head cue returns to zero at 7.0s; estimate tail duration above 0.15 px.
        active=[t for t,p in samples if t>=7.0 and abs(p)>.15]
        onset=next(t for t,p in samples if abs(p)>.15)
        summary[preset]={'observed_offset_onset':onset,
                         'peak_residual_stage_px':max(abs(p) for _,p in samples),
                         'final_tail_sample':max(active) if active else None,
                         'at_loop_boundary':samples[-1][1]}
        assert active and samples[-1][1]==0
    chart.save(OUT/'spring-curves.png')
    (OUT/'spring-trace.json').write_text(json.dumps({'summary':summary,'samples':traces},indent=2)+'\n')
    return summary


def protect_and_compare(browser, url):
    old, e1 = page_for(browser,url,'?articulation=head')
    new, e2 = page_for(browser,url,'?gateb=head-hair')
    quick, e3 = page_for(browser,url,'?gateb=head-hair&spring=quick')
    protection = {}
    for label,t,degrees in [('left',3.75,4),('right',5.95,-4)]:
        angle=math.radians(degrees)
        x,y=705-570,519-640
        px=570+math.cos(angle)*x-math.sin(angle)*y
        py=640+math.sin(angle)*x+math.cos(angle)*y
        boxes={'hf01':(px-7,py-7,px+7,py+7),'neck':(601,646,622,671)}
        protection[label]={}
        for state in ('open','half','closed'):
            base,geo=capture(old,t,0,state)
            shot,_=capture(new,t,0,state)
            protection[label][state]={k:changed(crop(base,geo,rect),crop(shot,geo,rect))
                                      for k,rect in boxes.items()}
    assert not (e1+e2+e3)
    assert all(n==0 for side in protection.values() for state in side.values() for n in state.values())
    rows=[]
    for t in (3.4,4.15,7.2):
        rows.append([(f'{name} {t:g}s',crop(*capture(page,t,0),(337,144,810,817)))
                     for name,page in [('Gate A',old),('Damped',new),('Quick',quick)]])
    gate.sheet(rows,'spring-comparison.png',(245,292))
    motion=[]
    for t in (2.8,2.85,2.9,3.0,7.2,7.5,7.8):
        a,geo=capture(old,t,0)
        b,_=capture(new,t,0)
        rect=(680,560,819,747)
        delta=np.abs(np.asarray(crop(a,geo,rect),dtype=np.int16)-np.asarray(crop(b,geo,rect),dtype=np.int16))
        motion.append(dict(time=t,delta_gt_2=int((np.max(delta,axis=2)>2).sum())))
    for page in (old,new,quick):
        page.close()
    return {'protected':protection,'tipRender':motion}


def finger_trajectory(browser,url):
    import cv2

    page=browser.new_page(viewport={'width':1440,'height':900},device_scale_factor=2)
    page.goto(url+'?gateb=finger')
    page.wait_for_function('window.__pkpilot?.ready')
    before,geo=capture(page,4,0,only=('body',))
    x,y,k=geo
    points=np.array([[950,830],[955,829],[960,826],[966,826],[989,831]],dtype=np.float32)
    origins=(points*np.float32(k)+np.array([x,y],dtype=np.float32)).reshape(-1,1,2)
    initial=cv2.cvtColor(np.asarray(before),cv2.COLOR_RGBA2GRAY)
    metrics=[]
    original=np.linalg.norm(points[-1]-points[0])
    for t in (4.0,4.33,4.66,5.2,6.0):
        pose,_=capture(page,t,0,only=('body',))
        result=cv2.cvtColor(np.asarray(pose),cv2.COLOR_RGBA2GRAY)
        tracked,ok,_=cv2.calcOpticalFlowPyrLK(initial,result,origins,None,winSize=(13,13),maxLevel=1)
        assert ok.all()
        xy=(tracked.reshape(-1,2)-np.array([x,y]))/k
        radius=np.linalg.norm(xy[-1]-xy[0])
        metrics.append(dict(t=t,tip_stage=xy[0].round(2).tolist(),
             tip_displacement_px=float(np.linalg.norm(xy[0]-points[0])),
             joint_delta_px=float(np.linalg.norm(xy[-1]-points[-1])),
             tracked_radius_pct=float(100*(radius/original-1))))
    page.close()
    return {'referencePoints':points.tolist(),'trajectorySamples':metrics}


def verify(browser, baseline, current):
    results={'regression':{},'modes':{},'mobile':{}}
    for mobile in (False,True):
        for name,query in (('idle',''),('head','?articulation=head'),('arm','?articulation=arm'),
                           ('both','?articulation=both'),('rollback','?idle=b01')):
            old,e1=page_for(browser,baseline,query,mobile)
            new,e2=page_for(browser,current,query,mobile)
            pairs=[changed(capture(old,t,s,eye)[0],capture(new,t,s,eye)[0])
                   for t,s,eye in ((0,.74,'open'),(3.75,.74,'half'),(4.65,1,'closed'),(9.9,1,'open'))]
            assert not (any(pairs) or e1 or e2), (name,pairs,e1,e2)
            results['regression'][f'{name}-{mobile}']=pairs
            old.close()
            new.close()

    for mode,t,control in (('finger',4.66,''),('hair',3.4,''),('head-hair',3.4,'?articulation=head'),
                           ('arm-finger',4.66,'?articulation=arm'),('combined',4.66,'?articulation=both')):
        page,e1=page_for(browser,current,'?gateb='+mode)
        a,e2=page_for(browser,current,control)
        pose,geo=capture(page,t,0)
        base,_=capture(a,t,0)
        still=capture(page,0,0)[0]
        loop=[changed(still,capture(page,s,0)[0]) for s in (9.9,10,20,30)]
        repeating=changed(pose,capture(page,t+20,0)[0])
        idle_fixed=capture(page,0,1,only=FIXED)[0]
        fixed=[changed(idle_fixed,capture(page,i,1,only=FIXED)[0]) for i in (4.6,7,26.6)]
        contact=changed(crop(*capture(page,t,1),(15,1320,248,1444)),
                        crop(*capture(a,t,1),(15,1320,248,1444)))
        assert not any(loop+fixed+[repeating,contact]) and not (e1+e2), (mode,loop,fixed,repeating,contact)
        diff=changed(pose,base)
        assert diff>0
        results['modes'][mode]=dict(changed=diff,loopNeutral=loop,repeatDelta=repeating,fixed=fixed,contact=contact)
        if mode=='finger':
            start=capture(page,4.0,0,only=('body',))[0]
            moved=capture(page,t,0,only=('body',))[0]
            region=(936,815,1000,845)
            central=changed(crop(start,geo,region),crop(moved,geo,region))
            palm=changed(crop(start,geo,(905,850,991,916)),crop(moved,geo,(905,850,991,916)))
            assert central and not palm
            results['finger']={'digitRegionChanged':central,'palmChanged':palm,
                               'controlNeutralRest':changed(still,capture(page,6.2,0)[0])}
            cols=[]
            for label,i in (('Neutral',start),('Finger bends',moved)):
                cols.append((label,crop(i,geo,(910,776,1040,879)).resize((390,309),Image.Resampling.NEAREST)))
            gate.sheet([cols],'finger-pose.png',(390,309))
        if mode=='head-hair':
            with_hair,_=capture(page,t,0,only=('hair_front','hair_side','hair_back'))
            no_hair,_=capture(a,t,0,only=('hair_front','hair_side','hair_back'))
            root=changed(crop(with_hair,geo,(330,120,780,310)),crop(no_hair,geo,(330,120,780,310)))
            tips=changed(crop(with_hair,geo,(670,545,925,825)),crop(no_hair,geo,(670,545,925,825)))
            assert not root and tips
            results['hairRender']={'rootChanged':root,'tipChanged':tips}
            rows=[]
            for time in (3.4,4.35,7.2):
                rows.append([(f'{label} {time:g}s',crop(*capture(source,time,0),(340,140,811,819)))
                             for label,source in (('Gate A',a),('Follow-through',page))])
            gate.sheet(rows,'hair-stills.png',(300,340))
        page.close()
        a.close()
        mobile,errors=page_for(browser,current,'?gateb='+mode,mobile=True)
        assert not errors and mobile.evaluate('document.documentElement.scrollWidth===innerWidth')
        results['mobile'][mode]='PASS'
        mobile.close()
    results['springs']=trace_springs(browser,current)
    (OUT/'hair-protection.json').write_text(json.dumps(protect_and_compare(browser,current),indent=2)+'\n')
    (OUT/'finger-trajectory.json').write_text(json.dumps(finger_trajectory(browser,current),indent=2)+'\n')
    return results


def videos(browser,current):
    recordings={}
    for name,query,length in (('gate-a','?articulation=both',12),('gate-a-head','?articulation=head',12),
                              ('head-hair','?gateb=head-hair',12),('finger','?gateb=finger',12),
                              ('arm-finger','?gateb=arm-finger',12),('combined','?gateb=combined',34)):
        recordings[name]=gate.record(browser,current,query,name,length)
        print(name,recordings[name]['sceneSeconds'],recordings[name]['completeBlinks'],flush=True)
    return recordings


def encode(recordings):
    for name,opts in [('finger','crop=130:140:590:386,scale=460:-2,setsar=1'),
                      ('arm-finger','crop=180:180:545:364,scale=460:-2,setsar=1'),
                      ('combined',None)]:
        target=OUT/f'{name}.mp4'
        ff=['ffmpeg','-v','error','-y','-i',str(WORK/f'{name}.webm')]
        if opts:
            ff+=['-vf',opts]
        subprocess.run(ff+['-c:v','libx264','-crf','20','-threads','3','-pix_fmt','yuv420p',
                           '-fps_mode','vfr','-movflags','+faststart',str(target)],check=True)
        duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration',
                                                '-of','csv=p=0',str(target)]))
        recordings[name]['videoSeconds']=duration
    assert recordings['combined']['videoSeconds']>=30 and recordings['combined']['sceneSeconds']>=30
    compare_video(WORK/'gate-a.webm',WORK/'combined.webm',OUT/'gate-a-vs-gate-b.mp4')
    compare_video(WORK/'gate-a-head.webm',WORK/'head-hair.webm',OUT/'hair-follow.mp4',(270,56,325,350))


def performance(browser,baseline,current):
    data={}
    modes=(('baseline',baseline),('gate-b-off',current),('gate-b-combined',current+'?gateb=combined'))
    for run in range(2):
        for name,url in (modes if run==0 else reversed(modes)):
            row=perf_round(browser,url,False,6)
            data.setdefault(name,[]).append(row)
            print(name,row,flush=True)
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline')
    parser.add_argument('current')
    parser.add_argument('--record',action='store_true')
    parser.add_argument('--performance',action='store_true')
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    WORK.mkdir(parents=True,exist_ok=True)
    gate.OUT,gate.WORK=OUT,WORK
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path='/usr/bin/chromium',args=SOFTWARE)
        result=videos(b,args.current) if args.record else performance(b,args.baseline,args.current) if args.performance else verify(
            b,args.baseline,args.current)
        b.close()
    if args.record:
        encode(result)
    file='recordings' if args.record else 'performance' if args.performance else 'qa'
    (OUT/f'{file}.json').write_text(json.dumps(result,indent=2)+'\n')
