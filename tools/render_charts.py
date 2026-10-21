"""Render preserved aggregate measurements; never runs a model or recalculates GT."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'docs/data'
OUT=ROOT/'docs/charts'
ORANGE='#ef5a28'
TEAL='#177e89'
INK='#18314a'
GRAY='#718096'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'text.color':INK,
 'axes.labelcolor':INK,'axes.titleweight':'bold','axes.spines.top':False,
 'axes.spines.right':False,'axes.edgecolor':'#cbd5e0','grid.color':'#e8edf2',
 'savefig.facecolor':'white','svg.fonttype':'none'})

def save(fig,name):
    OUT.mkdir(parents=True,exist_ok=True)
    for ext in ('png','svg'):
        fig.savefig(OUT/(name+'.'+ext),dpi=170,bbox_inches='tight',metadata={'Creator':'M&C aggregate chart renderer'})
    plt.close(fig)

def main():
    metrics=json.loads((DATA/'actual-metrics.json').read_text(encoding='utf-8'))
    rows=metrics['rows']
    surface=next(x for x in rows if x['source_id']=='SURFACE-DEV32')
    casting=next(x for x in rows if x['source_id']=='CASTING-A512' and x['positive_images']==16)
    extension=next(x for x in rows if x['source_id']=='CASTING-A512' and x['positive_images']==64)
    assert casting['image_recall']==extension['image_recall']==1 and casting['normal_FPR']==extension['normal_FPR']==0
    amf=next(x for x in rows if x['id'].startswith('Team AMF'))
    anmf=next(x for x in rows if x['id'].startswith('Team ANMF'))
    thread=next(x for x in rows if x['source_id']=='THREAD-CONDITIONAL')
    native=next(x for x in rows if x['source_id']=='THREAD-NATIVE-EXPERIMENT')
    selected=[surface,casting,amf,anmf]
    names=['Surface GTweighted200\nDEV32, 12 defect / 20 normal',
           'Casting A512 head200\nDEV160, 80 defect / 80 normal',
           'Team AMF, raw policy\n1,056 images: 477 defect / 579 normal',
           'Team ANMF, raw policy\n983 images: 447 defect / 536 normal']
    colors=[ORANGE,TEAL,TEAL,TEAL]
    y=np.arange(len(selected))
    fig,axes=plt.subplots(2,2,figsize=(16,10),gridspec_kw={'wspace':.66,'hspace':.68})
    fig.subplots_adjust(top=.85,bottom=.16,left=.17,right=.97)
    fig.suptitle('M&C | Preserved development measurements',x=.04,y=.98,ha='left',fontsize=23,weight='bold')
    fig.text(.04,.928,'Different datasets and tasks: descriptive results, not a leaderboard or current resident-model attestation.',fontsize=12)
    for ax,key,title,target,xmax in (
        (axes[0,0],'image_recall','Image-level defect recall',95,110),
        (axes[0,1],'normal_FPR','Normal false-positive rate (zoomed axis)',2,5)):
        values=[r[key]*100 for r in selected]
        ax.barh(y,values,color=colors,height=.55)
        ax.scatter(values,y,color=colors,s=36,zorder=3)
        ax.set_yticks(y,names,fontsize=9);ax.invert_yaxis()
        ax.set_xlim(0,xmax);ax.set_xlabel('Percent (%)');ax.set_title(title,loc='left',pad=13)
        ax.xaxis.grid(True);ax.set_axisbelow(True)
        ax.axvline(target,color=GRAY,ls='--',lw=1.5,label=f'Target {target}%')
        ax.legend(loc='lower right',frameon=False,fontsize=8)
        for i,v in enumerate(values):ax.text(v+xmax*.018,i,f'{v:.2f}%',va='center',fontsize=10,weight='bold')
    ax=axes[1,0]
    vals=[surface['instance_IoU05_one_to_one_recall']*100,surface['box_precision']*100,native['instance_IoU05_one_to_one_recall']*100,native['box_precision']*100]
    labels=['Surface: instance recall (2/20 GT)','Surface: box precision (2/3 boxes)',
            'Thread separate experiment: recall (6/27 GT)','Thread separate experiment: precision (6/63 boxes)']
    ax.barh(range(4),vals,color=[ORANGE,ORANGE,GRAY,GRAY],height=.55)
    ax.set_yticks(range(4),labels,fontsize=9);ax.invert_yaxis();ax.set_xlim(0,110)
    ax.set_title('Instance localization | IoU >= 0.5, 1:1',loc='left',pad=13)
    ax.set_xlabel('Percent (%)');ax.axvline(90,color=GRAY,ls='--',lw=1.5)
    ax.xaxis.grid(True);ax.set_axisbelow(True)
    for i,v in enumerate(vals):ax.text(v+2,i,f'{v:.2f}%',va='center',fontsize=10,weight='bold')
    ax=axes[1,1]
    value=thread['type_macro_F1']*100
    ax.barh([0],[value],color=ORANGE,height=.35);ax.set_ylim(-.7,.7);ax.set_xlim(0,110)
    ax.set_yticks([0],['Thread T7\nGT-ROI conditional only'],fontsize=10)
    ax.set_title('Supported-type macro F1',loc='left',pad=13)
    ax.set_xlabel('Macro F1 x 100');ax.axvline(90,color=GRAY,ls='--',lw=1.5)
    ax.text(value+1.5,0,f'{value:.2f}',va='center',weight='bold',fontsize=13)
    ax.text(.02,.05,'27 GT ROIs / 14 defect images; 26 correct ROI labels.\nGT ROI is supplied. End-to-end type F1 is unmeasured.',transform=ax.transAxes,fontsize=10)
    ax.xaxis.grid(True);ax.set_axisbelow(True)
    fig.text(.04,.055,'Dashed lines are targets, not measurements. Missing metrics stay unmeasured.\nSmall, exposed DEV samples do not certify factory performance; zero observed false positives does not prove population FPR <= 2%.\nThread localization is a separate unadopted experiment. Source IDs, exact counts and source SHA-256: docs/data/actual-metrics.json.',fontsize=10,linespacing=1.65)
    save(fig,'performance')
    series=json.loads((DATA/'series.json').read_text(encoding='utf-8'))
    assert series['smoothing_or_interpolation'] is False
    fig,axes=plt.subplots(1,2,figsize=(15,5.6))
    fig.subplots_adjust(top=.77,bottom=.23,wspace=.27)
    fig.suptitle('M&C | Recorded TRAIN loss over optimizer steps',x=.04,y=.97,ha='left',fontsize=22,weight='bold')
    fig.text(.04,.875,'Two independent frozen-backbone runs; all 200 recorded points per run. No smoothing, interpolation or new training.',fontsize=11)
    for ax,run,color in zip(axes,series['series'],[ORANGE,TEAL]):
        points=run['points'];steps=[p['step'] for p in points];loss=[p['loss'] for p in points]
        assert steps==list(range(1,201))
        ax.plot(steps,loss,color=color,lw=1.7)
        ax.scatter([steps[0],steps[-1]],[loss[0],loss[-1]],color=color,s=28,zorder=3)
        ax.set_title(run['id'].replace(' TRAIN loss',''),loc='left',fontsize=12,pad=12)
        ax.set_xlabel('Actual optimizer update');ax.set_ylabel('Recorded training loss (lower is better)')
        ax.set_xlim(1,200);ax.set_ylim(bottom=0);ax.grid(True,alpha=.8)
        ax.text(.98,.94,f"{loss[0]:.4f} -> {loss[-1]:.4f}",transform=ax.transAxes,ha='right',va='top',weight='bold',color=color)
        exposure_key='cumulative_optimizer_row_exposures' if 'cumulative_optimizer_row_exposures' in points[-1] else 'cumulative_optimizer_photo_exposures'
        unit='input-row exposures' if 'row_' in exposure_key else 'photo exposures'
        ax.text(0,-.25,f"{points[-1][exposure_key]:,} cumulative {unit}; not unique images",transform=ax.transAxes,fontsize=9)
    fig.text(.04,.035,'TRAIN loss is not accuracy, recall or false-positive rate. Intermediate-checkpoint same-GT DEV performance is unmeasured.\nOnly final checkpoint results are available; a rising validation-performance curve cannot be inferred.',fontsize=10,linespacing=1.5)
    save(fig,'training-progress')
    print(json.dumps({'charts':['performance.png','performance.svg','training-progress.png','training-progress.svg'],'training_points':[len(s['points']) for s in series['series']],'new_training_or_inference':False}))

if __name__=='__main__':main()
