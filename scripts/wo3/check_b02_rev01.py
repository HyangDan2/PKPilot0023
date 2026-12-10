#!/usr/bin/env python3
"""REV.01 controlled render comparisons and one-shot UAT recordings."""
import argparse
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw

import check_b02_gate1 as gate
from check_b02_gate1 import capture, changed, crop, page_for, sync_playwright, SOFTWARE

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/b02/rev01-evidence'
WORK=ROOT/'work/b02/rev01'
LANDMARKS={
    'eye_left':(521,428), 'eye_right':(640,493), 'nose':(585,499), 'lip':(550,535),
    'chin':(555,584), 'ear_edge':(452,467), 'cheek_left':(480,465),
    'cheek_right':(672,511), 'face_top':(595,380), 'hair_root':(604,314),
    'crown_clasp':(464,263), 'neck_cup_left':(477,614),
    'neck_cup_right':(610,657), 'necklace':(562,694)
}
NECK_KEYS={'neck_cup_left','neck_cup_right','necklace'}
PAIRS={
 'eye_span':('eye_left','eye_right'), 'nose_to_eye':('nose','eye_right'),
 'mouth_to_nose':('lip','nose'), 'face_width_proxy':('cheek_left','cheek_right'),
 'face_height_proxy':('face_top','chin'), 'jaw_to_ear':('chin','ear_edge'),
 'root_to_clasp':('hair_root','crown_clasp')
}


def face_geometry(rest, moving, geo, degrees, annotation=None):
    a,b=(cv2.cvtColor(np.asarray(im),cv2.COLOR_RGBA2GRAY) for im in (rest,moving))
    ox,oy,k=geo
    offset=np.array([ox,oy])
    keys=list(LANDMARKS)
    source=np.array([LANDMARKS[key] for key in keys],np.float32)*k+offset
    pivot=np.array([570.,640.])*k+offset
    angle=np.deg2rad(degrees)
    rotation=np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])
    expected=(source-pivot)@rotation.T+pivot
    for i,key in enumerate(keys):
        if key in NECK_KEYS:
            expected[i]=source[i]
    start=source.reshape(-1,1,2).astype(np.float32)
    initial=expected.reshape(-1,1,2).astype(np.float32)
    tracked,ok,_=cv2.calcOpticalFlowPyrLK(a,b,start,initial,winSize=(17,17),maxLevel=1,
                                         flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
    assert ok.all(), [key for key,valid in zip(keys,ok.ravel()) if not valid]
    tracked=tracked.reshape(-1,2)
    unturned=(tracked-pivot)@rotation+pivot
    scale={}
    for name,(first,second) in PAIRS.items():
        i,j=keys.index(first),keys.index(second)
        delta=np.linalg.norm(unturned[i]-unturned[j])/np.linalg.norm(source[i]-source[j])
        scale[name]=round(float((delta-1)*100),3)
    attachments={key:round(float(np.linalg.norm(tracked[i]-expected[i])),2)
                 for i,key in enumerate(keys) if key in NECK_KEYS or key in ('hair_root','crown_clasp','ear_edge')}
    if annotation:
        out=Image.new('RGB',(rest.width*2,rest.height+24),'#211b28')
        for side,image,points in ((0,rest,source),(1,moving,tracked)):
            out.paste(image,(side*rest.width,0),image)
            draw=ImageDraw.Draw(out)
            for key,(x,y) in zip(keys,points):
                x+=side*rest.width
                color='#f2b36d' if key in NECK_KEYS else '#77e8de'
                draw.ellipse((x-2,y-2,x+2,y+2),fill=color)
            px,py=pivot+np.array([side*rest.width,0])
            draw.line((px-6,py,px+6,py),fill='white')
            draw.line((px,py-6,px,py+6),fill='white')
            draw.text((side*rest.width+12,rest.height+6),'Neutral' if side==0 else 'REV.01 +4 degrees',fill='white')
        out.save(OUT/annotation)
    return {'ratioDeltaPercent':scale,'attachmentResidualScreenPx':attachments,
            'stageLandmarks':LANDMARKS}


def compare(browser,frozen,rejected,current):
    results={'geometry':{},'regression':{},'neutral':{},'mobile':{}}
    idle,err=page_for(browser,current)
    for suffix,source,expected in (('?idle=b01',frozen,''),('',rejected,''),('?gesture=1',rejected,'?gesture=1'),
                                   ('?expressive=1',rejected,'?expressive=1')):
        before,e1=page_for(browser,source,expected)
        after,e2=page_for(browser,current,suffix)
        pairs=[changed(capture(before,t,strength,eye)[0],capture(after,t,strength,eye)[0])
               for t,strength,eye in ((1.15,.74,'open'),(3.45,1,'half'),(4.7,.74,'closed'))]
        assert not any(pairs) and not(e1+e2)
        results['regression'][suffix or 'Profile C']=pairs
        before.close()
        after.close()

    for degree in (4,6,8):
        head,errors=page_for(browser,current,f'?articulation=head&range={degree}')
        stats=[]
        for time,angle in [(3.75,degree),(5.95,-degree)]:
            rest,geo=capture(idle,time,0)
            pose,_=capture(head,time,0)
            stats.append(face_geometry(rest,pose,geo,angle,
                                       'attachment-points.png' if degree==4 and angle>0 else None))
        assert not errors
        results['geometry'][str(degree)]=stats
        head.close()

    rows=[]
    for trial in ('head','arm','both'):
        page,errors=page_for(browser,current,f'?articulation={trial}')
        fixed=('background','foreground')
        # The arm comparison uses its own corrected static plate throughout the trial.
        still,geo=capture(page,0,1,only=fixed)
        max_rest,_=capture(page,10,1)
        idle_after,_=capture(idle,10,1)
        static=[changed(still,capture(page,t,s,only=fixed)[0]) for t in (3.75,4.5,5.95,7.08) for s in (.74,1)]
        rest_pose=[changed(capture(page,0,0)[0],capture(page,10,0)[0])]
        contact=[changed(crop(*capture(page,t,1),(15,1320,248,1444)),
                         crop(*capture(idle,t,1),(15,1320,248,1444))) for t in (3.75,4.5,7.08,10)]
        diff=np.any(np.asarray(max_rest)!=np.asarray(idle_after),axis=2)
        allowed=np.zeros_like(diff)
        x,y,k=geo
        allowed[round(y+752*k):round(y+1028*k),round(x+815*k):round(x+1068*k)]=True
        outside=int((diff & ~allowed).sum())
        assert not any(static+rest_pose+contact) and not outside and not errors
        results['neutral'][trial]=dict(static=static,returnDelta=rest_pose,contact=contact,
                                      idleDelta=int(diff.sum()),idleDeltaOutsideRepair=outside)
        if trial=='head':
            for t in (3.75,5.95):
                rows.append([(f'{t:g}s {state}',crop(*capture(page,t,1,state),(450,355,750,598)))
                             for state in ('open','half','closed')])
        page.close()
        mob,em=page_for(browser,current,f'?articulation={trial}',mobile=True)
        assert not mob.evaluate('document.documentElement.scrollWidth-innerWidth') and not em
        results['mobile'][trial]='PASS'
        mob.close()
    gate.sheet(rows,'blink-attachment.png',(230,170))
    selected = results['geometry']['4']
    assert max(abs(delta) for pose in selected for delta in pose['ratioDeltaPercent'].values()) < 2
    (OUT/'arm-geometry.json').write_text(json.dumps(arm_geometry(browser,rejected,current),indent=2)+'\n')
    assert not err
    idle.close()
    return results


def arm_geometry(browser, rejected, current):
    page, errors = page_for(browser, current, '?articulation=arm')
    rest, geo = capture(page, 0, 0)
    lifted, _ = capture(page, 4.5, 0)
    lowered, _ = capture(page, 7.08, 0)
    measures = gate.track(lifted, lowered, geo, (852,776,1045,921))
    palm=(921,801,997,884)
    a,b=(cv2.cvtColor(np.asarray(crop(image,geo,palm)),cv2.COLOR_RGBA2GRAY) for image in (rest,lifted))
    origin=cv2.goodFeaturesToTrack(a,maxCorners=50,qualityLevel=.02,minDistance=2)
    motion,valid,_=cv2.calcOpticalFlowPyrLK(a,b,origin,None,winSize=(15,15),maxLevel=2)
    valid=valid.ravel().astype(bool)
    fit,inliers=cv2.estimateAffinePartial2D(origin[valid],motion[valid],method=cv2.RANSAC,
                                          ransacReprojThreshold=1)
    assert fit is not None and inliers.sum()>=5 and not errors
    measures.update(palmFitScale=float(np.hypot(fit[0,0],fit[1,0])),palmFitInliers=int(inliers.sum()))
    page.close()
    before,e1=page_for(browser,rejected,'?articulation=arm&range=2')
    after,e2=page_for(browser,current,'?articulation=arm&range=2')
    posed=[capture(p,4.5,1) for p in (before,after)]
    isolated=[capture(p,4.5,1,only=['background']) for p in (before,after)]
    region=(820,755,1067,1030)
    gate.sheet([
        [(label,crop(*item,region)) for label,item in zip(('REJECT arm','REV.01 arm'),posed)],
        [(label,crop(*item,region)) for label,item in zip(('REJECT background','REV.01 restoration'),isolated)],
    ],'arm-occlusion.png',(370,406))
    assert not (e1+e2)
    before.close()
    after.close()
    return measures


def compare_video(left,right,target,box=None):
    if box:
        x,y,w,h=box
        transform=f'crop={w}:{h}:{x}:{y},scale=560:-2,setsar=1'
    else:
        transform='scale=520:-2,setsar=1'
    filters=f'[0:v]{transform}[a];[1:v]{transform}[b];[a][b]hstack=shortest=1'
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(left),'-i',str(right),'-filter_complex_threads','2',
                    '-filter_complex',filters,'-c:v','libx264','-crf','21','-threads','3','-pix_fmt','yuv420p',
                    '-movflags','+faststart',str(target)],check=True)


def record_all(browser,frozen,rejected,current):
    records={}
    for name,url,query in (
        ('b01',frozen,''),('rejected-head',rejected,'?articulation=head'),
        ('rejected-arm',rejected,'?articulation=arm&range=2'),('head',current,'?articulation=head'),
        ('arm',current,'?articulation=arm'),('both',current,'?articulation=both'),
    ):
        records[name]=gate.record(browser,url,query,name,12)
        print(name,records[name]['completeBlinks'],flush=True)
    return records


def publish_video():
    for name in ('b01','head','arm','both'):
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(WORK/f'{name}.webm'),
                        '-c:v','libx264','-crf','21','-threads','3','-pix_fmt','yuv420p',
                        '-fps_mode','vfr','-movflags','+faststart',str(OUT/f'{name}.mp4')],check=True)
    for part,box in [('head',(250,66,330,300)),('arm',(516,373,172,238))]:
        left,right=(WORK/f'{name}.webm' for name in (f'rejected-{part}',part))
        compare_video(left,right,OUT/f'{part}-before-after.mp4')
        compare_video(left,right,OUT/f'{part}-zoom.mp4',box)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(WORK/'both.webm'),
                    '-vf','crop=520:580:151:35','-c:v','libx264','-crf','21','-threads','3',
                    '-pix_fmt','yuv420p','-movflags','+faststart',str(OUT/'both-zoom.mp4')],check=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen')
    parser.add_argument('rejected')
    parser.add_argument('current')
    parser.add_argument('--record',action='store_true')
    parser.add_argument('--performance',action='store_true')
    args=parser.parse_args()
    gate.OUT, gate.WORK = OUT, WORK
    OUT.mkdir(parents=True,exist_ok=True)
    WORK.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=SOFTWARE)
        if args.performance:
            from check_wo6 import perf_round
            result = {}
            profiles = [('rejected_profile_c',args.rejected),('profile_c',args.current),
                        ('head',args.current+'?articulation=head'),('arm',args.current+'?articulation=arm'),
                        ('both',args.current+'?articulation=both')]
            for run in range(2):
                for name,url in (profiles if run==0 else reversed(profiles)):
                    result.setdefault(name,[]).append(perf_round(browser,url,False,5))
                    print(name,result[name][-1],flush=True)
        elif args.record:
            result = record_all(browser,args.frozen,args.rejected,args.current)
        else:
            result = compare(browser,args.frozen,args.rejected,args.current)
        browser.close()
    if args.record:
        publish_video()
    (OUT/('performance.json' if args.performance else 'recordings.json' if args.record else 'qa.json')).write_text(json.dumps(result,indent=2)+'\n')
