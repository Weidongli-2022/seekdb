"""Draw report figures from data/results.json."""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'images'
R = json.loads((ROOT/'data'/'results.json').read_text(encoding='utf-8'))
for path in [Path('C:/Windows/Fonts/msyh.ttc'), Path('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc')]:
    if path.exists():
        font_manager.fontManager.addfont(str(path))
        plt.rcParams['font.sans-serif'] = [font_manager.FontProperties(fname=path).get_name()]
        break
plt.rcParams.update({'axes.unicode_minus': False, 'font.size': 11,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.titleweight': 'bold', 'axes.labelcolor':'#344054',
                     'text.color':'#24354b', 'axes.edgecolor':'#bdc7d4',
                     'figure.facecolor':'white', 'savefig.facecolor':'white'})
BLUE = '#2c659c'
TEAL = '#248476'
ORANGE = '#c57b32'
GRAY = '#e4e9ef'


def save(fig, name):
    fig.savefig(OUT/name, dpi=190, bbox_inches='tight', pad_inches=.18)
    plt.close(fig)
    print(name)


def box(ax, x, y, w, h, text, fill='#edf4fa', color=BLUE, size=12):
    ax.add_patch(FancyBboxPatch((x,y), w,h,boxstyle='round,pad=0.012,rounding_size=0.025',
                               linewidth=1.2, edgecolor=color,facecolor=fill))
    ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=size,linespacing=1.7)


def arrow(ax, x1,y1,x2,y2, color=BLUE):
    ax.annotate('',(x2,y2),(x1,y1),arrowprops={'arrowstyle':'->','lw':1.6,'color':color,
                                            'shrinkA':5,'shrinkB':5})


def query_path():
    fig,ax=plt.subplots(figsize=(12.5,3.2));ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
    ax.text(.01,.94,'一条 SQL 的执行过程',fontsize=16,weight='bold')
    xs=[.02,.225,.43,.635,.84]
    labels=['SQL\n条件与投影','解析与语义检查\n表、列、类型','优化器\n比较访问路径','执行器\n过滤、排序、取行','查询结果\n本实验均为 10 行']
    for x,t in zip(xs,labels):box(ax,x,.49,.14,.28,t,size=10.5)
    for a,b in zip(xs,xs[1:]):arrow(ax,a+.14,.63,b,.63)
    box(ax,.355,.09,.245,.20,'统计信息 / 可用索引',fill='#f5f7fa',color='#7e90a3',size=11)
    box(ax,.645,.09,.32,.20,'主表扫描 / 索引扫描 / 回表',fill='#f5f7fa',color='#7e90a3',size=11)
    arrow(ax,.477,.29,.5,.49)
    arrow(ax,.8,.29,.705,.49)
    ax.text(.025,.17,'观察证据\nEXPLAIN QUERY PLAN\nSQL 虚拟机指令次数',fontsize=10.5,linespacing=1.5)
    save(fig,'01_query_path.png')


def wal_snapshot():
    fig,(a,b)=plt.subplots(2,1,figsize=(12.5,5.2),gridspec_kw={'height_ratios':[1.1,1]})
    a.set(xlim=(-.3,4.4),ylim=(-.45,1.5));a.axis('off')
    a.text(-.25,1.35,'双连接读取：读事务保留原快照',fontsize=14,weight='bold')
    a.hlines(.35,0,4,color='#a2aebe',linewidth=2)
    labels=['读连接首次读取\n129','写连接提交\n89','原读事务再次读取\n129','读连接结束事务','读连接新一次读取\n89']
    for x,t in enumerate(labels):
        a.scatter(x,.35,s=85,color=ORANGE if x==1 else BLUE,zorder=3)
        a.text(x,.63,t,ha='center',va='bottom',fontsize=10.5)
    a.text(2,-.12,'第一次读取建立快照  →  同一读事务使用该快照',ha='center',fontsize=10.5,color=BLUE)
    b.set(xlim=(0,1),ylim=(0,1));b.axis('off')
    b.text(.01,.94,'进程在 COMMIT 后直接退出，再观察检查点前后的文件',fontsize=14,weight='bold')
    w=R['wal_checkpoint']
    box(b,.02,.18,.265,.51,'初始状态\nprice = 129\n主文件摘要 = H0',size=11)
    box(b,.367,.18,.265,.51,f'提交后，进程直接退出\n重开读到 price = 89\n主文件 = H0；WAL = {w["wal_bytes_after_commit"]:,} 字节',size=11)
    box(b,.713,.18,.265,.51,'执行检查点\n主文件摘要变为 H1\nWAL = 0 字节',fill='#edf7f2',color=TEAL,size=11)
    arrow(b,.285,.435,.367,.435);arrow(b,.632,.435,.713,.435)
    fig.tight_layout(h_pad=1.6)
    save(fig,'02_wal_snapshot.png')


def vectors():
    rows=R['vector']['hnsw'];xs=list(range(len(rows)));efs=[r['ef_search'] for r in rows]
    fig,(a,b)=plt.subplots(1,2,figsize=(12.7,4.3))
    recall=[100*r['recall'] for r in rows]
    a.plot(xs,recall,'o-',color=BLUE,lw=2.2,ms=7)
    a.axhline(90,color=ORANGE,ls='--',lw=1.3,label='目标 Recall@10 = 90%')
    for x,y in zip(xs,recall):a.annotate(f'{y:.2f}%',(x,y),xytext=(0,10),textcoords='offset points',ha='center',fontsize=9.5)
    a.set(xticks=xs,xticklabels=efs,xlabel='efSearch',ylabel='Recall@10（%）',ylim=(30,106),title='搜索范围增加，召回逐步提高')
    a.grid(axis='y',alpha=.2);a.legend(loc='lower right',fontsize=9.5)
    b.plot(xs,[r['qps']/1000 for r in rows],'o-',color=TEAL,lw=2.2,label='QPS / 1,000')
    b.set(xticks=xs,xticklabels=efs,xlabel='efSearch',ylabel='每秒查询数（千次）',title='吞吐和尾延迟同时变化')
    c=b.twinx();c.spines['right'].set_visible(True)
    c.plot(xs,[r['p99_ms'] for r in rows],'s--',color=ORANGE,lw=2,label='P99')
    c.set_ylabel('P99（毫秒）',color=ORANGE);c.tick_params(axis='y',colors=ORANGE)
    b.tick_params(axis='y',colors=TEAL);b.grid(axis='y',alpha=.2)
    b.set_ylabel('每秒查询数（千次）',color=TEAL)
    fig.suptitle('Faiss HNSW：20,000 × 64 维，M=12，单线程，三轮中位数',fontsize=13,y=1.025)
    fig.tight_layout(w_pad=3.2)
    save(fig,'03_hnsw_tradeoff.png')


def filtering():
    fig,(a,b)=plt.subplots(2,1,figsize=(12.5,6.3),gridspec_kw={'height_ratios':[1,1.3]})
    near={1,2,3,7,13,20};far={15,16,17,18,19,20}
    for y,eligible in [(1,near),(0,far)]:
        for i in range(1,21):
            a.scatter(i,y,s=105,color=BLUE if i in eligible else GRAY,zorder=3,edgecolors='white')
    a.axvspan(.4,10.45,color='#edf4fa',zorder=0)
    for v,color in [(10.5,ORANGE),(16.5,'#8f9eac'),(17.5,TEAL)]:a.axvline(v,color=color,ls='--',lw=1.2)
    a.text(5.3,1.49,'前 10 个候选',ha='center',color=ORANGE,fontsize=10)
    a.set(xlim=(.4,20.6),ylim=(-.5,1.8),yticks=[0,1],yticklabels=['合格点集中在远端','合格点集中在近端'],
          xticks=list(range(1,21)),xlabel='按距离从近到远排列的记录 ID',title='同为 30% 通过率，前 10 个候选经过过滤后，Top 3 返回条数为 3 和 0')
    a.spines['left'].set_visible(False);a.tick_params(axis='y',length=0)
    ns=list(range(3,31));ps=[1-sum(math.comb(n,i)*.3**i*.7**(n-i) for i in range(3)) for n in ns]
    b.plot(ns,ps,color=BLUE,lw=2)
    b.axhline(.95,color=TEAL,ls='--',lw=1.2)
    for n in [10,R['filter']['binomial_n_for_95_percent']]:
        p=ps[ns.index(n)];b.scatter(n,p,color=ORANGE,s=55,zorder=4)
        b.annotate(f'n={n}，概率 {p:.2%}',(n,p),xytext=(12,-24 if n>10 else 10),textcoords='offset points',fontsize=10)
    b.set(xlim=(3,30),ylim=(0,1.06),xlabel='候选数量 n',ylabel='至少取得 3 条合格记录的概率',
          title='独立通过、p=0.3 的二项分布模型')
    b.grid(alpha=.18)
    fig.tight_layout(h_pad=2)
    save(fig,'04_filter_candidates.png')


def products():
    fig,axes=plt.subplots(2,4,figsize=(12.5,6.1))
    for ax,r in zip(axes.flat,R['hybrid']['records']):
        ax.imshow(Image.open(OUT/f'product_{r["id"]}.png'));ax.axis('off')
        state='可检索' if r['active'] else '已下架'
        ax.set_title(f'{r["id"]}  {r["title"].replace(" ", "·")}\n{state}',fontsize=10.5,color=BLUE if r['active'] else '#8e6b64',pad=4)
    fig.suptitle('图文检索小实验：用前景 RGB 构造图像特征，用标题词项计算 BM25',fontsize=13,y=1.015)
    fig.tight_layout(h_pad=1.7)
    save(fig,'05_product_corpus.png')


def asynchronous():
    fig,ax=plt.subplots(figsize=(12.6,4.6));ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
    ax.text(.015,.94,'AI 列生成与向量索引维护：两个可分别观察的时间段',fontsize=15,weight='bold')
    box(ax,.02,.40,.235,.37,'业务事务提交  t0\n源数据为新版本\nAI 列状态 PENDING',size=11)
    box(ax,.385,.40,.235,.37,'分组结果提交  t1\n类型、版本、任务校验通过\n成功列 READY / 失败列 FAILED',fill='#edf7f2',color=TEAL,size=10.5)
    box(ax,.75,.40,.23,.37,'向量索引可查  t2\n变更流消费新向量\nANN 获取新候选',fill='#fbf4e9',color=ORANGE,size=11)
    arrow(ax,.255,.585,.385,.585);arrow(ax,.62,.585,.75,.585,color=ORANGE)
    ax.text(.32,.34,'模型调用、重试\n组内等待、条件写回',ha='center',va='top',fontsize=10.5,linespacing=1.7)
    ax.text(.685,.34,'异步索引维护\n消费已提交的向量变更',ha='center',va='top',fontsize=10.5,linespacing=1.7)
    ax.annotate('',(.62,.105),(.02,.105),arrowprops={'arrowstyle':'|-|','lw':1.2,'color':BLUE})
    ax.text(.32,.015,'生成完成延迟 = t1 − t0',ha='center',fontsize=11)
    ax.annotate('',(.98,.105),(.62,.105),arrowprops={'arrowstyle':'|-|','lw':1.2,'color':ORANGE})
    ax.text(.8,.015,'索引维护延迟 = t2 − t1',ha='center',fontsize=11)
    save(fig,'06_async_stages.png')


if __name__=='__main__':
    for f in [query_path,wal_snapshot,vectors,filtering,products,asynchronous]:f()
